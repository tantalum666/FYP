import asyncio
import json
import threading

import pytest

from desk.app import create_app
from desk.voice_turns import VoiceTurns
from test_voice_omni import QuietOmni, begin


def test_offer_activity_tracks_only_outstanding_tools_in_this_turn():
    clock = VoiceTurns()
    clock.continuous_speech = True
    receipt = clock.end()
    turn = receipt["turn_id"]
    clock.tool("first", "hotel_rate_search")
    clock.tool("second", "review_current_offer")
    assert clock.work_wait(turn)["activity"] == "review"
    clock.delivered(turn, "second", {"saved": False})
    assert clock.work_wait(turn)["activity"] == "hotel"
    clock.delivered(turn, "first", {"saved": False})
    assert "activity" not in clock.work_wait(turn)
    assert clock.work_wait(turn + 1) is None


def test_merchant_activity_clears_after_site_reply():
    turns = VoiceTurns()
    turns.continuous_speech = True
    turn = turns.end()["turn_id"]
    turns.tool("seller", "merchant_search")
    assert turns.work_wait(turn)["activity"] == "merchant"
    turns.delivered(turn, "seller", {"saved": False})
    assert "activity" not in turns.work_wait(turn)


def test_live_pause_can_resume_and_late_speech_is_played_on_the_same_turn():
    now = [50.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.continuous_speech = True
    turns.capture_started()
    turns.transcript("I was thinking")
    first = turns.capture_ended(600)
    assert first["timeout_ms"] == 60000
    now[0] = 105
    assert turns.poll() is None  # 55 seconds after the first acoustic end.
    assert turns.capture_started() == {"type": "turn_listening", "reason": "speech_resumed", "turn_id": 1}
    now[0] = 114
    assert turns.poll() is None  # Still speaking past the first pause's deadline.
    turns.transcript("I would like to go from")
    second = turns.capture_ended(64600)
    assert first["turn_id"] == second["turn_id"]
    now[0] = 173.99
    assert turns.poll() is None
    now[0] = 174
    assert turns.poll()["reason"] == "reply_delayed"
    assert turns.poll() is None
    now[0] = 179
    signal = turns.response_wait()
    assert signal["input_end_ms"] is None and signal["captured_input_end_ms"] == 64600
    assert turns.response_wait() is None
    packet = turns.audio()
    timing = turns.playback({
        **packet, "elapsed_ms": 65000, "timing_source": "output_timestamp",
        "endpoint_source": "capture_energy",
    })
    assert timing["response_started"]
    assert timing["resumed_inputs"] == timing["delayed_replies"] == 1
    assert not turns.history


def test_continuous_speech_still_bounds_real_work_and_unplayed_output():
    now = [1.0]
    turns = VoiceTurns(clock=lambda: now[0], live_wait=10)
    turns.continuous_speech = True
    turns.end()
    turns.tool("draft", "calendar_create_draft")
    now[0] = 9
    assert turns.capture_started() is None
    now[0] = 12
    assert turns.poll()["code"] == "VOICE_TURN_TIMEOUT"
    turns.finish("timeout")
    turns.end()
    now[0] = 24
    assert turns.poll()["reason"] == "reply_delayed"
    turns.audio()
    now[0] = 35
    assert turns.poll()["code"] == "VOICE_PLAYBACK_UNCONFIRMED"


def test_playback_survives_acoustic_overlap_until_confirmed_new_speech():
    turns = VoiceTurns()
    waiting = turns.end()
    packet = turns.audio()
    turns.capture_started()
    assert turns.capture_ended(400) is None
    assert turns.current.id == waiting["turn_id"] == packet["turn_id"]
    assert not turns.history

    turns.capture_started()
    turns.confirmed_interruption()
    next_wait = turns.capture_ended(1000)
    assert next_wait["turn_id"] == waiting["turn_id"] + 1
    assert next_wait["input_end_ms"] == 1000
    assert [turn["outcome"] for turn in turns.history] == ["interrupted"]

    turns.capture_started()
    turns.finish("played")
    assert turns.capture_ended(1360) is None
    assert turns.current is None


def test_delivered_review_card_waits_for_owner_without_claiming_spoken_success():
    now = [0.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.start()
    turns.end()
    turns.tool("status")
    turns.delivered(1, "status", {"connected": True})
    assert turns.review_waiting(1) is None
    turns.tool("draft")
    now[0] = 7
    turns.delivered(1, "draft", {"proposal": {"id": "actual-pending-draft"}, "sent": False})
    assert turns.review_waiting(1) == {"type": "turn_review", "turn_id": 1}
    now[0] = 12
    assert turns.poll() is None
    assert turns.summary("waiting")["first_played_ms"] is None
    assert not turns.summary("waiting")["response_started"]
    turns.start()
    turns.end()
    now[0] = 23
    assert turns.poll()["code"] == "VOICE_TURN_TIMEOUT"


@pytest.mark.parametrize(
    "has_image,question,requires_tool",
    [
        (True, "图片上的会议是几点？", False),
        (True, "What time is the meeting in this screenshot?", False),
        (False, "图片上的会议是几点？", True),
        (True, "下周有几场会议？", True),
        (False, "下個星期有幾多個會議？", True),
        (False, "Check my appointments next week", True),
        (False, "帮我创建一个会议", False),
        (False, "沿用刚才那段行程，我从哪个城市出发？只回答地名。", False),
        (False, "What city did I mention earlier in our itinerary?", False),
        (False, "我的旅行行程准备从香港出发。", False),
        (False, "复述刚才说的会议名称。", False),
        (False, "刚才聊过这个，现在请查日历，明天有几场会议？", True),
        (False, "Check my calendar for the meeting we discussed earlier.", True),
        (False, "明天的行程", True),
        (False, "不要查日历，复述一下我刚才说的行程。", False),
        (False, "What meetings do I have tomorrow?", True),
        (False, "Create a meeting for me", False),
    ],
)
def test_visual_schedule_answers_do_not_require_unrelated_database_query(
    has_image, question, requires_tool
):
    now = [0.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.start()
    turns.transcript(question, visual_context=has_image)
    turns.end()
    issued = turns.audio()
    now[0] = 2
    result = turns.playback(
        {
            **issued,
            "elapsed_ms": 2000,
            "timing_source": "output_timestamp",
            "endpoint_source": "capture_energy",
        }
    )
    assert result["response_started"] is not requires_tool
    now[0] = 11
    assert (turns.poll() is not None) is requires_tool


def test_revised_transcript_can_change_the_source_but_cannot_erase_actual_work():
    turns = VoiceTurns()
    turns.transcript("明天的日程")
    assert turns.current.needs_tool
    turns.transcript("明天的日程是我举的例子，请复述我刚才说的出发地。")
    assert not turns.current.needs_tool
    turns.tool("read", "calendar_query")
    turns.transcript("复述这段行程。")
    assert turns.current.needs_tool


def test_first_sound_does_not_satisfy_a_calendar_query_or_extend_deadline():
    now = [100.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.start()
    turns.transcript("下周有什么会议")
    turns.end(2400)
    first = turns.audio()
    now[0] = 102
    result = turns.playback(
        {
            "turn_id": 1,
            "audio_id": first["audio_id"],
            "elapsed_ms": 2000,
            "timing_source": "output_timestamp",
            "endpoint_source": "capture_energy",
        }
    )
    assert not result["response_started"] and not result["semantic_verified"]
    now[0] = 105
    assert turns.poll()["type"] == "turn_slow"
    assert turns.poll() is None
    turns.end(4000)  # repeated VAD / response events cannot extend the deadline
    now[0] = 110
    assert turns.poll()["code"] == "VOICE_TURN_TIMEOUT"


def test_all_tool_calls_must_return_and_audio_must_actually_play():
    now = [1.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.start()
    turns.end()
    turns.tool("a")
    turns.tool("b")
    turns.delivered(1, "a", {"occurrences": []})
    assert not turns.audio()["after_tool"]
    turns.delivered(1, "b", {"occurrences": []})
    audio = turns.audio()
    assert audio["after_tool"]
    now[0] = 6
    assert turns.poll()["type"] == "turn_slow"  # network receipt is not playback
    assert turns.playback({"turn_id": 1, "audio_id": 999, "elapsed_ms": 1}) is None
    result = turns.playback(
        {
            "turn_id": 1,
            "audio_id": audio["audio_id"],
            "elapsed_ms": 4900,
            "timing_source": "output_timestamp",
            "endpoint_source": "capture_energy",
        }
    )
    assert result["response_started"] and result["post_tool_played_ms"] == 4900
    now[0] = 12
    assert turns.poll() is None


def test_sequential_reads_get_distinct_playback_receipts_and_a_bounded_work_window():
    now = [100.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.end()
    def played(packet):
        return turns.playback({**packet, "elapsed_ms": (now[0] - 100) * 1000,
                               "timing_source": "output_timestamp", "endpoint_source": "capture_energy"})
    now[0] = 103
    turns.tool("calendar", "calendar_query")
    turns.delivered(1, "calendar", {"occurrences": []})
    first = turns.audio()
    assert first["tool_round"] == 1 and played(first)["response_started"]
    now[0] = 106
    turns.tool("tasks", "task_query")
    turns.delivered(1, "tasks", {"tasks": []})
    assert not played(first)["response_started"]
    assert turns.work_wait(1)["remaining_ms"] == 10000
    now[0] = 111
    assert turns.poll()["type"] == "turn_slow"
    assert turns.poll() is None
    second = turns.audio()
    assert second["tool_round"] == 2 and played(second)["response_started"]
    assert turns.summary("played")["played_tool_round"] == 2
    now[0] = 117
    turns.tool("tasks", "task_query")
    turns.delivered(1, "tasks", {"tasks": []})
    assert turns.summary("played")["tool_rounds"] == 2

    for offset in (118, 124, 129):
        now[0] = offset
        turns.tool(str(offset), "task_query")
        turns.delivered(1, str(offset), {"tasks": []})
    now[0] = 130
    assert turns.poll()["code"] == "VOICE_TURN_TIMEOUT"


def test_late_playback_cannot_clear_timeout_or_a_new_turn():
    now = [1.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.end()
    audio = turns.audio()
    message = {
        "turn_id": 1,
        "audio_id": audio["audio_id"],
        "elapsed_ms": 10001,
        "timing_source": "output_timestamp",
        "endpoint_source": "capture_energy",
    }
    assert not turns.playback(message)["response_started"]
    now[0] = 12
    assert turns.poll()["code"] == "VOICE_TURN_TIMEOUT"
    turns.finish("timeout")
    turns.start()
    turns.end()
    assert turns.playback({**message, "elapsed_ms": 2}) is None
    assert turns.current.progress_at is None
    assert turns.history[0]["outcome"] == "timeout"


def test_zero_error_or_untrusted_timing_does_not_mark_success():
    turns = VoiceTurns()
    turns.end()
    turns.tool("x")
    turns.delivered(1, "x", {"error": "FAILED"})
    assert not turns.audio()["after_tool"]
    for value in [float("nan"), -1, True, "3"]:
        assert (
            turns.playback(
                {
                    "turn_id": 1,
                    "audio_id": 1,
                    "elapsed_ms": value,
                    "timing_source": "output_timestamp",
                    "endpoint_source": "capture_energy",
                }
            )
            is None
        )


@pytest.mark.parametrize("boundary", ["provider", "client"])
def test_silent_provider_times_out_without_waiting_for_session_idle(tmp_path, boundary):
    runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    runtime.voice.turn_factory = lambda: VoiceTurns(target=0.03, cutoff=0.12)

    async def scenario():
        provider = QuietOmni()
        voice, socket, running = await begin(runtime, provider)
        if boundary == "provider":
            await provider.queue.put(
                {"type": "input_audio_buffer.speech_stopped", "audio_end_ms": 2400}
            )
        else:
            await socket.incoming.put({"type": "input_ended"})
        events = []
        while True:
            event = await asyncio.wait_for(socket.outgoing.get(), 2)
            events.append(event)
            if event["type"] == "error":
                break
        assert events[-1]["code"] == "VOICE_TURN_TIMEOUT"
        assert any(e["type"] == "turn_slow" for e in events)
        await asyncio.wait_for(running, 2)
        assert not voice.active
        with runtime.store.connection() as db:
            recorded = json.loads(
                db.execute(
                    "SELECT details FROM records WHERE action='voice_session' ORDER BY sequence DESC LIMIT 1"
                ).fetchone()[0]
            )
        assert recorded["failure"] == {"code": "VOICE_TURN_TIMEOUT", "phase": "active"}
        await provider.queue.put({"type": "response.audio.delta", "delta": "AAA="})
        assert socket.outgoing.empty()

    asyncio.run(scenario())


def test_timed_out_slow_draft_is_cancelled_after_its_thread_returns(tmp_path):
    runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    runtime.voice.turn_factory = lambda: VoiceTurns(target=0.03, cutoff=0.12)
    entered, release = threading.Event(), threading.Event()
    original = runtime.assistant.tool

    def slow(*args, **kwargs):
        entered.set()
        release.wait(3)
        return original(*args, **kwargs)

    runtime.assistant.tool = slow

    async def scenario():
        provider = QuietOmni()
        _, socket, running = await begin(runtime, provider)
        try:
            await provider.queue.put(
                {
                    "type": "response.function_call_arguments.done",
                    "response_id": "r1",
                    "call_id": "draft",
                    "name": "calendar_create_draft",
                    "arguments": json.dumps(
                        {
                            "event": {
                                "title": "Synthetic late draft",
                                "start_local": "2026-10-24T15:00",
                                "end_local": "2026-10-24T16:00",
                            }
                        }
                    ),
                }
            )
            assert await asyncio.to_thread(entered.wait, 1)
            while (await asyncio.wait_for(socket.outgoing.get(), 2))["type"] != "error":
                pass
            await asyncio.wait_for(running, 2)
        finally:
            release.set()
        for _ in range(100):
            await asyncio.sleep(0.01)
            with runtime.store.connection() as conn:
                rows = conn.execute("SELECT state FROM assistant_proposals").fetchall()
            if rows and all(row["state"] == "cancelled" for row in rows):
                break
        assert rows and all(row["state"] == "cancelled" for row in rows)
        assert not any(m["type"] == "response.create" for m in provider.sent)

    asyncio.run(scenario())
