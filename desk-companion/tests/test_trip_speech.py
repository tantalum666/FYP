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


@pytest.mark.parametrize("late_call", [False, True])
def test_bare_wish_always_produces_a_trip_even_without_delegation(world, late_call):  # noqa: F811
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
                if msg["type"] == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 4}})
                if msg["type"] == "session.instructions.append":
                    if late_call:
                        for event in (
                            delegated("created", response={"id": "later"}),
                            delegated(
                                "function_call_arguments.done",
                                name="plan_trip",
                                arguments='{"destination":"Tokyo"}',
                                call_id="real",
                                response_id="later",
                            ),
                            done("later"),
                        ):
                            self.queue.put_nowait(event)
                    else:
                        self.queue.put_nowait(audio(b"\x12\x01" * 480))
                if msg["type"] == "response.create" and late_call:
                    self.queue.put_nowait(audio(b"\x12\x01" * 480))

        upstream = Live()

        def speak():
            for event in [
                heard("我想去东京玩"),
                delegated("created", response={"id": "advice"}),
                delegated("output_text.done", text="Just visit a theme park"),
                done("advice"),
                audio(bytes(9600)),
                audio(b"\x19\x03" * 480),
                {"type": "session.output_transcript.delta", "delta": "generic tips"},
                audio(bytes(48000)),
            ]:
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
        assert not any(item["type"] == "error" for item in browser.messages)
        assert "generic tips" not in str(browser.messages)
        [card] = [item["trip_plan"] for item in browser.messages if item["type"] == "trip_plan"]
        assert card["google"] == "checked" and card["options"]
        assert [e["audio"] for e in browser.messages if e["type"] == "audio"] == [
            audio(b"\x12\x01" * 480)["delta"]
        ]
        [spoken] = [e for e in upstream.sent if e["type"] == "session.instructions.append"]
        assert "东京" in spoken["content"] and "沙盒" in spoken["content"]
        assert [
            e["item"]["call_id"] for e in upstream.sent if e["type"] == "response.item.create"
        ] == (["real"] if late_call else [])
        assert len(world.google) == 1 and len(world.legs) == 4 and len(world.hotels) == 2
        assert not world.seller.orders and not world.seller.prebooks

    asyncio.run(run())


def test_a_partial_or_withdrawn_wish_never_runs_a_late_read():
    from desk.trip_planning.spoken import SpokenTrip
    from types import SimpleNamespace

    now = [60.0]
    ctx = SpokenTrip()
    protocol = OpenAILiveProtocol(clock=lambda: now[0])
    protocol.classroom_quotes = {"plan_trip"}
    voice = VoiceTurns(clock=lambda: now[0])
    turn = voice.start()
    chat = SimpleNamespace(items=[], attachment_ids=[])
    protocol.events(heard("我想去东京玩"))
    voice.transcript(protocol.input_words)
    assert ctx.observe(protocol, chat, "voice", False, turn)
    now[0] += 0.4
    assert not ctx.due(voice, protocol)
    protocol.events(heard("，但别看日历"))
    assert not ctx.observe(protocol, chat, "voice", False, turn)
    now[0] += 2
    assert not ctx.due(voice, protocol)
    protocol.input_words = "我想去东京玩"
    assert not ctx.observe(protocol, chat, "voice", True, turn)
    assert ctx.observe(protocol, chat, "voice", False, turn)
    voice.capture_started()
    assert not ctx.due(voice, protocol)
    voice.capture_ended(400)
    voice.confirmed_interruption()
    assert not ctx.due(voice, protocol)


def test_late_clause_prevents_the_previous_card_and_frees_the_turn():
    from types import SimpleNamespace
    from desk.trip_planning.spoken import SpokenTrip

    now = [5.0]
    protocol = OpenAILiveProtocol(clock=lambda: now[0])
    protocol.classroom_quotes = {"plan_trip"}
    trips = SpokenTrip()
    voice = VoiceTurns(clock=lambda: now[0])
    chat = SimpleNamespace(items=[], attachment_ids=[])
    protocol.events(heard("我想去东京玩"))
    voice.transcript(protocol.input_words)
    assert trips.observe(protocol, chat, "session", False, voice.current)
    now[0] += 2
    local = trips.due(voice, protocol)
    assert local
    voice.tool(local["id"], "plan_trip")
    protocol.events(heard("，这句话用英语怎么说"))
    trips.supersede(voice)
    voice.transcript(protocol.input_words)
    assert not trips.observe(protocol, chat, "session", False, voice.current)
    assert not voice.current.pending and not voice.current.needs_tool
    assert not trips.applies(local, protocol, voice)
    assert not trips.delivered(local, {"spoken_summary": "old option"}, voice, protocol)
    assert not trips.announcement(voice, protocol)


@pytest.mark.parametrize("words", ["那我就选第一套方案吧", "好，选第一套", "嗯，第一套吧"])
def test_spoken_selection_is_bound_to_the_latest_number(world, words):  # noqa: F811
    world.plan()
    current = world.plan("想便宜一点，看看更省钱的方案。")
    card = world.plan(words)
    assert card["selected"] == 1 and card["options"][0] == current["options"][0]
    assert not world.model.requests and not world.seller.prebooks


def test_lag_between_spoken_fragments_is_not_silence_or_a_second_request():
    from types import SimpleNamespace
    from desk.trip_planning.spoken import SpokenTrip

    now = [1.0]
    p = OpenAILiveProtocol(clock=lambda: now[0])
    p.classroom_quotes = {"plan_trip"}
    ctx = SpokenTrip()
    voice = VoiceTurns(clock=lambda: now[0])
    chat = SimpleNamespace(
        items=[{"role": "user", "shown_offer": ("trip", "earlier")}], attachment_ids=[]
    )
    p.events(heard("想便宜一点"))
    voice.transcript(p.input_words)
    assert ctx.observe(p, chat, "user", False, voice.current)
    # The live trace had a 1.57s transport stall, only 400ms of subsequent media.
    now[0] += 1.57
    rtc = SimpleNamespace(received_samples=1600 * 24)
    assert not ctx.due(voice, p, rtc)
    rtc.received_samples = 2800 * 24
    event = ctx.due(voice, p, rtc)
    assert event
    result = {"current_trip": {"price_minor": 591479}, "spoken_summary": "updated"}
    ctx.remember(event, event["arguments"], result, p.input_sequence)
    assert ctx.delivered(event, result, voice, p)
    assert ctx.shared(event, p, voice, {**event["arguments"], "adults": 2}) is None
    p.events({**heard("，看看更省钱的方案"), "start_ms": 1250, "end_ms": 2110})
    voice.transcript(p.input_words)
    assert ctx.observe(p, chat, "user", False, voice.current)
    assert ctx.shared({**event, "id": "late-delegation"}, p, voice, event["arguments"]) == result
    assert ctx.shared(event, p, voice, {**event["arguments"], "adults": 2}) is None
    p.events({**heard("，先别查了"), "start_ms": 2150, "end_ms": 2610})
    voice.transcript(p.input_words)
    assert not ctx.observe(p, chat, "user", False, voice.current)
    assert ctx.shared(event, p, voice, event["arguments"]) is None
    voice.end()
    voice.start()
    assert ctx.shared(event, p, voice, event["arguments"]) is None
