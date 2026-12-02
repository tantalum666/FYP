"""Per-utterance deadlines and content-free timing metadata.

Post-tool audio is a useful operational progress signal, not proof that the first
spoken word is semantically grounded. Only a labelled replay/human review can
certify the stricter five-second useful-answer SLO.
"""

import math
import re
import time
from dataclasses import dataclass, field

from .capabilities import CAPABILITIES
from .weather_conversation import direct_query


@dataclass
class Turn:
    id: int
    started: float
    ended: float | None = None
    input_end_ms: float | None = None
    weather_query: dict | None = None
    needs_tool: bool = False
    tool_delivered: bool = False
    tool_round: int = 0
    seen_calls: set = field(default_factory=set)
    wait_until: float | None = None
    pending: set = field(default_factory=set)
    issued: dict = field(default_factory=dict)
    first_received_ms: float | None = None
    first_text_ms: float | None = None
    first_played_ms: float | None = None
    post_tool_played_ms: float | None = None
    played_tool_round: int = 0
    playback_source: str | None = None
    endpoint_source: str | None = None
    progress_at: float | None = None
    slow_sent: bool = False
    review_ready: bool = False
    names: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)


class VoiceTurns:
    def __init__(self, clock=time.monotonic, target=5.0, cutoff=10.0):
        self.clock, self.target, self.cutoff = clock, target, cutoff
        self.current = None
        self.sequence = 0
        self.history = []
        self.capture_turn_id = None

    def capture_started(self):
        # Energy can also come from the speaker or the room during a reply.
        # Keep the current answer until a new user utterance is recognized.
        self.capture_turn_id = (self.current or self.start()).id

    def capture_ended(self, offset):
        active, self.capture_turn_id = self.capture_turn_id, None
        if active is not None and (not self.current or active != self.current.id):
            return None
        if not self.current or self.current.ended is None:
            return self.end(offset)
        return None

    def confirmed_interruption(self):
        turn = self.start()
        if self.capture_turn_id is not None:
            self.capture_turn_id = turn.id

    def start(self):
        if self.current and self.current.ended is None:
            return self.current
        self.finish("interrupted")
        self.sequence += 1
        self.current = Turn(self.sequence, self.clock())
        return self.current

    def end(self, input_end_ms=None):
        turn = self.current or self.start()
        if turn.ended is None:
            turn.ended = self.clock()
            turn.wait_until = turn.ended + self.cutoff
            if isinstance(input_end_ms, (float, int)) and math.isfinite(input_end_ms):
                turn.input_end_ms = max(0, input_end_ms)
        return {
            "type": "turn_waiting",
            "turn_id": turn.id,
            "input_end_ms": turn.input_end_ms,
            "target_ms": round(self.target * 1000),
            "timeout_ms": round(self.cutoff * 1000),
        }

    def transcript(self, value, *, visual_context=False):
        turn = self.current or self.start()
        visual_question = visual_context and re.search(
            r"image|screen|picture|photo|截图|图片|画面|屏幕|照片|相片", value, re.I
        )
        turn.weather_query = None if visual_question else direct_query(value)
        if visual_question and not turn.pending and not turn.tool_delivered:
            turn.needs_tool = False
        creation_request = re.search(
            r"(?:创建|新建|添加|新增).{0,12}(?:日程|会议|會議)|\b(?:create|add)\b.*\b(?:meeting|event|appointment)",
            value,
            re.I,
        )
        # A schedule question must not be satisfied by a pre-query filler sound.
        # Creation may legitimately ask for a missing date/duration before any tool.
        # Once a tool is issued, tool() independently gates its claimed result.
        if (
            not visual_question
            and not creation_request
            and re.search(
                r"日程|行程|日历|日曆|会议|會議|calendar|schedule|meeting|appointment", value, re.I
            )
        ):
            turn.needs_tool = True
            if turn.post_tool_played_ms is None:
                turn.progress_at = None

    def tool(self, call_id, name=None):
        turn = self.current or self.start()
        if call_id in turn.seen_calls:
            return turn.id
        was_answering = turn.progress_at is not None
        turn.seen_calls.add(call_id)
        turn.tool_round += 1
        if not turn.pending:
            turn.tool_delivered = False
        turn.needs_tool = True
        turn.progress_at = None
        turn.review_ready = False
        turn.pending.add(call_id)
        if name and len(turn.names) < 32:
            turn.names[call_id] = name
        cap = CAPABILITIES.get(name)
        if cap and cap.risk == "read":
            self._allow_read_progress(turn, cap.timeout, was_answering=was_answering)
        return turn.id

    def _allow_read_progress(self, turn, seconds, *, was_answering=False):
        # Each verified read has room to finish within the registry's limit.
        # A chain of reads still has a single, bounded lifetime.
        if turn.wait_until is None:
            return
        now = self.clock()
        if now < turn.wait_until or was_answering:
            turn.wait_until = min(turn.ended + 3 * self.cutoff, max(turn.wait_until, now + seconds))

    def work_wait(self, turn_id):
        turn = self.current
        if not turn or turn.id != turn_id or turn.wait_until is None:
            return None
        return {
            "type": "turn_work_wait",
            "turn_id": turn.id,
            "tool_round": turn.tool_round,
            "remaining_ms": max(0, round((turn.wait_until - self.clock()) * 1000)),
        }

    def delivered(self, turn_id, call_id, result):
        turn = self.current
        if not turn or turn.id != turn_id or call_id not in turn.pending:
            return
        turn.pending.discard(call_id)
        if (name := turn.names.pop(call_id, None)) and len(turn.steps) < 32:
            turn.steps.append(
                {
                    "tool": name,
                    "outcome": result.get("error") or "ok",
                    "saved": bool(result.get("saved")),
                    "at_ms": self.elapsed_ms(turn),
                }
            )
        if not result.get("error"):
            turn.tool_delivered = True
            cap = CAPABILITIES.get(name)
            if cap and cap.risk == "read":
                self._allow_read_progress(turn, self.cutoff)
            proposal = result.get("proposal")
            if isinstance(proposal, dict) and isinstance(proposal.get("id"), str):
                turn.review_ready = True

    def review_waiting(self, turn_id):
        turn = self.current
        if turn and turn.id == turn_id and turn.review_ready and not turn.pending:
            return {"type": "turn_review", "turn_id": turn.id}
        return None

    def audio(self):
        turn = self.current or self.start()
        if turn.ended is None:
            self.end()
        audio_id = len(turn.issued) + 1
        # Bound metadata even if a provider emits tiny packets indefinitely.
        if audio_id > 10000:
            raise ValueError("Too many audio packets")
        epoch = turn.tool_round if turn.tool_delivered and not turn.pending else 0
        turn.issued[audio_id] = epoch
        if turn.first_received_ms is None:
            turn.first_received_ms = round((self.clock() - turn.ended) * 1000, 1)
        return {"turn_id": turn.id, "audio_id": audio_id, "after_tool": bool(epoch), "tool_round": epoch}

    def text(self, value):
        turn = self.current
        if not turn or turn.ended is None or not value.strip():
            return None
        if turn.first_text_ms is None:
            turn.first_text_ms = round((self.clock() - turn.ended) * 1000, 1)
        if not turn.needs_tool or (turn.tool_delivered and not turn.pending):
            turn.progress_at = self.clock()
        return {"type": "turn_timing", **self.summary("text")}

    def playback(self, message):
        turn = self.current
        if (
            not turn
            or type(message.get("turn_id")) is not int
            or message.get("turn_id") != turn.id
            or turn.ended is None
        ):
            return None
        audio_id = message.get("audio_id")
        if type(audio_id) is not int or audio_id not in turn.issued:
            return None
        elapsed = message.get("elapsed_ms")
        source = message.get("timing_source")
        endpoint = message.get("endpoint_source")
        if (
            isinstance(elapsed, bool)
            or not isinstance(elapsed, (float, int))
            or not math.isfinite(elapsed)
            or not 0 <= elapsed <= 120000
            or source not in {"output_timestamp", "audio_context_estimate", "portaudio_dac"}
            or endpoint
            not in {"capture_energy", "provider_event", "fixture_annotation", "text_submit"}
        ):
            return None
        if turn.first_played_ms is None:
            turn.first_played_ms = round(elapsed, 1)
        epoch = turn.issued[audio_id]
        current_result = epoch > 0 and epoch == turn.tool_round and not turn.pending
        if current_result and turn.post_tool_played_ms is None:
            turn.post_tool_played_ms = round(elapsed, 1)
        if current_result:
            turn.played_tool_round = turn.tool_round
        turn.playback_source, turn.endpoint_source = source, endpoint
        if (
            self.clock() < turn.wait_until
            and elapsed < (turn.wait_until - turn.ended) * 1000
            and (not turn.needs_tool or current_result)
        ):
            turn.progress_at = self.clock()
        return {"type": "turn_timing", **self.summary("playing")}

    def poll(self):
        turn = self.current
        if (
            not turn
            or turn.ended is None
            or turn.progress_at is not None
            or (turn.review_ready and not turn.pending)
        ):
            return None
        elapsed = self.clock() - turn.ended
        if self.clock() >= turn.wait_until:
            return {"type": "error", "code": "VOICE_TURN_TIMEOUT", "turn_id": turn.id}
        if elapsed >= self.target and not turn.slow_sent:
            turn.slow_sent = True
            return {"type": "turn_slow", "turn_id": turn.id}
        return None

    def elapsed_ms(self, turn):
        return max(
            0,
            round((self.clock() - (turn.ended if turn.ended is not None else turn.started)) * 1000),
        )

    def activity(self, turn):
        return {"elapsed_ms": self.elapsed_ms(turn), "steps": list(turn.steps)}

    def summary(self, outcome):
        t = self.current
        if not t:
            return {}
        return {
            "turn_id": t.id,
            "outcome": outcome,
            "server_wait_ms": self.elapsed_ms(t),
            "tool_rounds": t.tool_round,
            "played_tool_round": t.played_tool_round,
            "first_received_ms": t.first_received_ms,
            "first_text_ms": t.first_text_ms,
            "first_played_ms": t.first_played_ms,
            "post_tool_played_ms": t.post_tool_played_ms,
            "timing_source": t.playback_source,
            "endpoint_source": t.endpoint_source,
            "semantic_verified": False,
            "response_started": t.progress_at is not None,
            "review_ready": t.review_ready,
        }

    def finish(self, outcome):
        if self.current:
            self.history.append(self.summary(outcome))
            self.history = self.history[-60:]
        self.current = None
