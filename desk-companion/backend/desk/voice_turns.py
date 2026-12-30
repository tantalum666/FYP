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

LIVE_WAIT_SECONDS = 60

# Public, coarse labels only. Tool arguments and supplier text stay on the desk.
OFFER_ACTIVITY = {
    "prepare_owner_plan": "plan",
    "plan_trip": "trip",
    "hotel_rate_search": "hotel",
    "live_flight_search": "flight",
    "public_shop_search": "catalog",
    "merchant_search": "merchant",
    "review_current_offer": "review",
    "price_alert_status": "alerts",
}


_PLAN_TOPIC = re.compile(r"日程|行程|日[历曆]|[会會][议議]|安排|\b(?:calendar|schedule|meetings?|appointments?|itinerary)\b", re.I)
_CALENDAR_SOURCE = re.compile(
    r"(?:查|翻|打开|打開|核[对對]|看看).{0,10}(?:日[历曆]|日程表)|日[历曆][上里裡中]"
    r"|\b(?:check|open|look at|look up|on)\s+(?:(?:my|the)\s+)?calendar\b", re.I
)
_RECALL_SOURCE = re.compile(
    r"[刚剛][才刚剛]|之前.{0,10}[说說提]|[我你][说說][过過]|[对對][话話][里裡中]|前面.{0,8}[说說提]|复述|複述"
    r"|\b(?:earlier|previously|repeat|recap)\b|\b(?:I|you|we)\s+(?:just\s+)?(?:said|mentioned|told|discussed)\b", re.I
)
_NO_CALENDAR_READ = re.compile(
    r"(?:不要|不用|无需|無需|别|別)(?:再|去)?(?:查(?:看)?|看|翻|核[对對])[^，。！？,.;!?]{0,8}(?:日[历曆]|日程表)"
    r"|\b(?:do not|don't|without)\s+(?:check(?:ing)?|open(?:ing)?|look(?:ing)? at)\s+(?:(?:my|the)\s+)?calendar\b", re.I
)
_PLAN_LOOKUP = re.compile(
    r"查[询詢看]|看看|列出|核[对對]|[几幾][多场場项項个個次点點]|多少|哪些|[什甚][么麼](?:時候|时候)"
    r"|有.{0,3}(?:什么|什麼|[没沒]有)|我的(?:日[历曆]|日程表?)"
    r"|\b(?:check|list|show|when|how many|what time|what is on|what's on|my calendar|my schedule"
    r"|what (?:meetings|appointments|events)|do I have|is there|are there)\b", re.I
)
_AGENDA_SHORTHAND = re.compile(
    r"\s*(?:(?:我|今天|明天|后天|後天|这周|這周|本周|下周|下週|本月|下个月|下個月)的?\s*)*"
    r"(?:日程|日[历曆]|行程|安排|[会會][议議])(?:是什么|是什麼|怎么样|怎麼樣)?[呢啊吗嗎。？?\s]*"
    r"|\s*(?:my|today['’]s|tomorrow['’]s)\s+(?:calendar|schedule|appointments|meetings|itinerary)[?.\s]*", re.I
)


def calendar_read_required(words):
    """Distinguish questions about the saved calendar from discussion of a plan."""
    words = _NO_CALENDAR_READ.sub("", words)
    if not _PLAN_TOPIC.search(words):
        return False
    creation = re.search(
        r"(?:创建|創建|新建|添加|新增).{0,12}(?:日程|[会會][议議])|\b(?:create|add)\b.*\b(?:meeting|event|appointment)",
        words, re.I,
    )
    if creation:
        return False
    if _CALENDAR_SOURCE.search(words):
        return True
    if _RECALL_SOURCE.search(words):
        return False
    return bool(_PLAN_LOOKUP.search(words) or _AGENDA_SHORTHAND.fullmatch(words))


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
    awaiting_continuation: bool = False
    last_user_words_at: float | None = None
    assistant_words_received: bool = False
    withheld_audio_packets: int = 0
    withheld_caption_fragments: int = 0
    pause_cue_sent: bool = False
    cue_grace_until: float | None = None
    resumed_inputs: int = 0
    delayed_replies: int = 0
    review_ready: bool = False
    response_announced: bool = False
    names: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)


class VoiceTurns:
    def __init__(self, clock=time.monotonic, target=5.0, cutoff=10.0, live_wait=LIVE_WAIT_SECONDS):
        self.clock, self.target, self.cutoff = clock, target, cutoff
        self.live_wait = live_wait
        self.current = None
        self.sequence = 0
        self.history = []
        self.capture_turn_id = None
        self.continuous_speech = False

    def _open_speech(self, turn):
        return (self.continuous_speech and not turn.response_announced
                and not turn.seen_calls and not turn.issued and turn.progress_at is None)

    @property
    def reply_wait(self):
        return self.live_wait if self.continuous_speech else self.cutoff

    def _work_limit(self, turn):
        return turn.ended + (self.live_wait if self.continuous_speech else 3 * self.cutoff)

    def capture_started(self):
        # Energy can also come from the speaker or the room during a reply.
        # Keep the current answer until a new user utterance is recognized.
        turn = self.current or self.start()
        self.capture_turn_id = turn.id
        if turn.ended is not None and self._open_speech(turn) and not turn.assistant_words_received:
            # A short acoustic pause is provisional until speech or work comes back.
            # Keep all the transcript fragments and the same logical turn.
            turn.ended = turn.input_end_ms = turn.wait_until = None
            turn.slow_sent = turn.awaiting_continuation = False
            turn.cue_grace_until = None
            turn.resumed_inputs += 1
            return {"type": "turn_listening", "turn_id": turn.id, "reason": "speech_resumed"}
        return None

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
            turn.wait_until = turn.ended + self.reply_wait
            if isinstance(input_end_ms, (float, int)) and math.isfinite(input_end_ms):
                turn.input_end_ms = max(0, input_end_ms)
        return {
            "type": "turn_waiting",
            "turn_id": turn.id,
            "input_end_ms": turn.input_end_ms,
            "target_ms": round(self.target * 1000),
            "timeout_ms": round(self.reply_wait * 1000),
        }

    def response_wait(self):
        turn = self.current
        if turn and (turn.response_announced or (not self.continuous_speech and turn.ended is not None)):
            return None
        event = self.end()
        self.current.response_announced = True
        if self.continuous_speech:
            # Older clients use input_end_ms to arm a destructive wall-clock timer.
            # Present their wait at response admission; current clients independently
            # measure true latency from the original microphone timestamp.
            event["captured_input_end_ms"] = event["input_end_ms"]
            event["input_end_ms"] = None
        return event

    def transcript(self, value, *, visual_context=False, expects_fare_lookup=False):
        if not value.strip():
            return
        turn = self.current or self.start()
        turn.last_user_words_at = self.clock()
        visual_question = visual_context and re.search(
            r"image|screen|picture|photo|截图|图片|画面|屏幕|照片|相片", value, re.I
        )
        turn.weather_query = None if visual_question else direct_query(value)
        # Providers can revise a fragment. Re-evaluate the whole utterance;
        # hearing a schedule noun in an early fragment must not latch a tool gate.
        turn.needs_tool = bool(turn.seen_calls) or (
            not visual_question and (expects_fare_lookup or calendar_read_required(value))
        )
        if turn.needs_tool and turn.post_tool_played_ms is None:
            turn.progress_at = None

    def tool(self, call_id, name=None):
        turn = self.current or self.start()
        if call_id in turn.seen_calls:
            return turn.id
        was_answering = turn.progress_at is not None
        turn.awaiting_continuation = False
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
            turn.wait_until = min(self._work_limit(turn), max(turn.wait_until, now + seconds))

    def work_wait(self, turn_id):
        turn = self.current
        if not turn or turn.id != turn_id or turn.wait_until is None:
            return None
        activity = next((OFFER_ACTIVITY[name] for name in reversed(turn.names.values())
                         if name in OFFER_ACTIVITY), None)
        return {
            "type": "turn_work_wait",
            "turn_id": turn.id,
            **({"activity": activity} if activity else {}),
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
            if (isinstance(proposal, dict) and isinstance(proposal.get("id"), str)) or (
                name in {"review_current_offer", "flight_purchase_review", "public_shop_search"}
                and result.get("review_ready") is True and result.get("state") == "review"
            ):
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
            if self.continuous_speech and not turn.seen_calls:
                # Only actual output can start a playback deadline on an open microphone.
                turn.awaiting_continuation = False
                turn.wait_until = self.clock() + self.reply_wait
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
            if self._open_speech(turn):
                if turn.last_user_words_at is not None and self.clock() - turn.last_user_words_at < self.reply_wait:
                    return None
                if turn.awaiting_continuation:
                    return None
                turn.awaiting_continuation = True
                turn.delayed_replies += 1
                return {"type": "turn_listening", "turn_id": turn.id, "reason": "reply_delayed"}
            code = "VOICE_TURN_TIMEOUT"
            if self.continuous_speech and not turn.seen_calls and turn.issued:
                code = "VOICE_PLAYBACK_UNCONFIRMED"
            return {"type": "error", "code": code, "turn_id": turn.id}
        if elapsed >= self.target and not turn.slow_sent and not self._open_speech(turn):
            turn.slow_sent = True
            return {"type": "turn_slow", "turn_id": turn.id}
        return None

    def pending_voice_wait(self):
        """An unanswered utterance gets its promised wait even if the socket is otherwise idle."""
        turn = self.current
        if not self.continuous_speech or turn is None or turn.progress_at is not None:
            return False
        latest_words = turn.last_user_words_at
        if latest_words is None and not turn.issued and not turn.seen_calls:
            return False
        return self.clock() < max(
            turn.wait_until or 0,
            turn.cue_grace_until or 0,
            latest_words + self.live_wait if latest_words is not None else 0,
        )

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
            "resumed_inputs": t.resumed_inputs,
            "delayed_replies": t.delayed_replies,
            "pause_cue_sent": t.pause_cue_sent,
            "withheld_audio_packets": t.withheld_audio_packets,
            "withheld_caption_fragments": t.withheld_caption_fragments,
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
