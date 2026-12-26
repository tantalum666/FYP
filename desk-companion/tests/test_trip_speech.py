"""Live can combine the unverified acknowledgement and the actual reply into one suppressed phrase."""

import asyncio
import base64
import json

import pytest

from desk.openai_live import OPENAI_LIVE_ENDPOINT, OpenAILiveProtocol
from desk.voice import VoiceConfig
from desk.voice_turns import VoiceTurns
from test_trip_planning import world  # noqa: F401
from voice_fixtures import Provider, Socket


def audio(raw):
    return {"type": "session.output_audio.delta", "delta": base64.b64encode(raw).decode()}


def heard(text):
    return {
        "type": "session.input_transcript.delta",
        "delta": text,
        "start_ms": 100,
        "end_ms": 1200,
    }


def delegated(kind, **extra):
    return {
        "type": "response.event",
        "delegation_id": "dlg",
        "event": {"type": "response." + kind, **extra},
    }


def done(ident):
    return delegated(
        "completed",
        response={
            "id": ident,
            "status": "completed",
            "usage": {"input_tokens": 1, "output_tokens": 1},
        },
    )


def test_withheld_phrase_gets_one_complete_summary_without_another_supplier_read(world):  # noqa: F811
    async def run():
        service = world.rt.voice
        service.config = VoiceConfig(
            "openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fixture", "marin"
        )

        class Live(Provider):
            async def send(self, raw):
                msg = json.loads(raw)
                self.sent.append(msg)
                if msg["type"] == "session.start":
                    self.queue.put_nowait(
                        {"type": "session.started", "session": {"model": "gpt-live-1.2"}}
                    )
                elif msg["type"] == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 4}})
                elif msg["type"] == "response.item.create":
                    # The card is already on screen while the unwanted phrase is still in progress.
                    self.queue.put_nowait(audio(b"\x21\x01" * 4800))
                    self.queue.put_nowait(
                        {"type": "session.output_transcript.delta", "delta": "unverified"}
                    )
                    self.queue.put_nowait(audio(bytes(9600)))
                elif msg["type"] == "response.create":
                    self.queue.put_nowait(delegated("created", response={"id": "again"}))
                    self.queue.put_nowait(done("again"))
                    self.queue.put_nowait(audio(bytes(48000)))
                elif msg["type"] == "session.instructions.append":
                    self.queue.put_nowait(audio(b"\x08\x01" * 480))

        upstream = Live()

        def speak():
            for event in (
                heard("我想去东京玩"),
                delegated("created", response={"id": "one"}),
                delegated(
                    "function_call_arguments.done",
                    name="plan_trip",
                    arguments=json.dumps({"destination": "Tokyo"}),
                    call_id="first",
                    response_id="one",
                ),
                audio(bytes(9600)),
                audio(b"\x32\x01"),
                done("one"),
            ):
                upstream.queue.put_nowait(event)

        class Browser(Socket):
            async def send_json(self, event):
                await super().send_json(event)
                if event["type"] in ("audio", "error"):
                    self.queue.put_nowait({"type": "stop"})

        browser = Browser(when_ready=speak)
        service.connector = lambda *a, **kw: upstream
        principal = service.consume(service.ticket(world.owner)["ticket"])
        await asyncio.wait_for(service.run(browser, principal, "zh"), timeout=9)
        assert not any(e["type"] == "error" for e in browser.messages)
        output = [e["audio"] for e in browser.messages if e["type"] == "audio"]
        assert output == [audio(b"\x08\x01" * 480)["delta"]]
        assert "unverified" not in str(browser.messages)
        [cue] = [e for e in upstream.sent if e["type"] == "session.instructions.append"]
        assert "沙盒试算" in cue["content"] and "还没预订" in cue["content"]
        assert len([i for i in upstream.sent if i["type"] == "response.item.create"]) == 1
        assert len(world.legs) == 4 and len(world.hotels) == 2

    asyncio.run(run())


@pytest.mark.parametrize(
    "condition",
    [
        "continued",
        "interrupted",
        "audible",
        "captioned",
        "cancelled",
        "paused",
        "closed",
        "undrained",
        "timed_out",
        "normal",
    ],
)
def test_recovery_cannot_replay_a_superseded_or_spoken_summary(condition):
    now = [10.0]
    p = OpenAILiveProtocol(clock=lambda: now[0])
    p.confirmed_model = "gpt-live-1.2"
    voice = VoiceTurns(clock=lambda: now[0])
    t = voice.start()
    voice.end()
    voice.tool("c", "plan_trip")
    p.events(heard("这套就好"))
    p.events(audio(bytes(9600)))
    p.events(audio(b"\x32\x01"))
    p.withhold_phrase()
    receipt = {
        "current_trip": {
            "number": 2,
            "stops": 0,
            "price_minor": 425111,
            "sandbox": True,
            "selected": True,
        }
    }
    p.result(
        {"id": "c", "name": "plan_trip", "_turn_id": t.id, "_quote_group": p.input_group}, receipt
    )
    voice.delivered(t.id, "c", receipt)
    p.events(delegated("created", response={"id": "released"}))
    now[0] += 1
    p.events(done("released"))
    assert not p.missed_trip_reply(t)
    if condition != "undrained":
        p.events(audio(bytes(48000)))
    if condition == "continued":
        p.events(heard("先不要了"))
    if condition == "interrupted":
        voice.confirmed_interruption()
    if condition == "audible":
        voice.audio()
    if condition == "captioned":
        t.assistant_words_received = True
    if condition == "cancelled":
        p.cancel_requested = True
    if condition == "paused":
        p.events({"type": "session.paused"})
    if condition == "closed":
        p.closing = True
    if condition == "timed_out":
        now[0] += 30
    now[0] += 3
    cue = p.missed_trip_reply(voice.current)
    if condition == "normal":
        assert cue and "已选第2套" in cue["content"] and not p.missed_trip_reply(t)
    else:
        assert cue is None
