import asyncio
import base64
import json
import pytest
from types import SimpleNamespace

from desk.openai_live import OpenAILiveProtocol, OPENAI_LIVE_ENDPOINT
from desk.persona import voice_instructions
from desk.voice import VoiceConfig
from desk.app import create_app
from desk.capabilities import CAPABILITIES
from desk.voice_settings import VoiceRegistration, VoiceSelection


def config():
    return VoiceConfig("openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fictional-key", "marin")


def caption(role, text, start, end):
    return {"type": "session." + role + "_transcript.delta", "delta": text,
            "start_ms": start, "end_ms": end}


def test_sparse_first_utterance_does_not_resume_half_an_acknowledgement():
    protocol = OpenAILiveProtocol()
    packet = {"type": "session.output_audio.delta", "delta": base64.b64encode(b"\x00\x10" * 480).decode()}
    protocol.events(caption("input", "查机票", 0, 800))
    protocol.events(caption("output", "我来", 900, 1200))
    protocol.withhold_phrase(1200)
    assert not protocol.events(packet)
    assert not protocol.events(caption("output", "查查", 1200, 1600))
    assert not protocol.events(packet)
    answer = protocol.events(caption("output", "航班查到了", 1900, 2350))
    assert answer[0]["text"] == "航班查到了" and protocol.events(packet)[0]["type"] == "audio"


def test_clear_speech_keeps_the_call_but_drops_superseded_tools_and_captions():
    protocol = OpenAILiveProtocol()
    packet = {"type": "session.output_audio.delta", "delta": base64.b64encode(b"\x00\x10" * 480).decode()}
    def delegated(event):
        return protocol.events({"type": "response.event", "delegation_id": "previous", "event": event})

    first = protocol.events(caption("input", "查日历", 0, 900))[0]
    delegated({"type": "response.created", "response": {"id": "old-call"}})
    assert protocol.interrupt_speech()["type"] == "session.instructions.append"
    assert not protocol.events(packet)
    assert not protocol.events(caption("output", "尾句", 900, 1040))
    assert not protocol.events(caption("input", "迟到的旧词", 100, 650))
    assert not protocol.events(packet)
    following = protocol.events(caption("input", "等等，改明天", 1080, 1400))[0]
    assert following["caption_group"] != first["caption_group"]
    assert protocol.input_words == "等等，改明天"
    assert not delegated({"type": "response.function_call_arguments.done", "name": "calendar_query",
                          "call_id": "retired", "arguments": "{}"})
    assert not protocol.events(caption("output", "旧回复", 909, 1020))
    assert not protocol.events(packet)
    finished = delegated({"type": "response.completed", "response": {
        "id": "old-call", "status": "completed", "usage": {"input_tokens": 10, "output_tokens": 2},
    }})
    assert [e["type"] for e in finished] == ["usage"]
    assert protocol.events(caption("output", "明天", 1450, 1810))
    assert protocol.events(packet)[0]["type"] == "audio"


def test_matching_wake_cue_is_immediate_but_cannot_finish_live_turn_or_trigger_second_greeting(tmp_path):
    import wave
    from voice_fixtures import Provider, Socket

    async def run():
        runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
        service = runtime.voice
        service.config = config()
        selected = service.settings.current()
        path = service.settings.wake_path(selected, "zh", service.config.model)
        path.parent.mkdir(exist_ok=True)
        pcm = b"\0\x10" * 12240
        with wave.open(str(path), "wb") as out:
            out.setparams((1, 2, 24000, 0, "NONE", "NONE"))
            out.writeframes(pcm)
        path.chmod(0o600)
        assert service.settings.wake_audio(selected, "zh", service.config.model) == pcm
        assert service.settings.wake_audio(selected, "en", service.config.model) is None
        assert service.settings.wake_audio({**selected, "version": 42}, "zh", service.config.model) is None
        assert service.settings.wake_audio({**selected, "voice": "willow"}, "zh", service.config.model) is None

        class Live(Provider):
            async def send(self, raw):
                item = json.loads(raw)
                self.sent.append(item)
                if item["type"] == "session.start":
                    self.queue.put_nowait({"type": "session.started"})
                if item["type"] == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 1}})

        owner = {"kind": "owner", "session": runtime.store.create_owner_session()}
        for supported, triggered, language, expected in (
            (True, True, "zh", True), (False, True, "zh", False),
            (True, False, "zh", False), (True, True, "en", False),
        ):
            provider = Live()
            client = Socket()
            at_connect = []
            def connect(*args, **kwargs):
                at_connect.extend(client.messages)
                return provider
            service.connector = connect
            principal = service.consume(service.ticket(owner)["ticket"])
            await asyncio.wait_for(
                service.run(client, principal, language, wake_triggered=triggered, wake_cue=supported), 6
            )
            assert any(item["type"] == "ready" for item in client.messages)
            assert [m["type"] for m in at_connect] == (["wake_cue"] if expected else [])
            if expected:
                assert base64.b64decode(at_connect[0]["audio"]) == pcm
                assert "just called your name" not in json.dumps(provider.sent)
                assert not any(m["type"] == "turn_complete" for m in client.messages)
            if triggered and not expected:
                assert json.dumps(provider.sent).count("just called your name") == 1
                assert not any(item["type"] == "session.commentary.append" for item in provider.sent)
        path.chmod(0o644)
        assert service.settings.wake_audio(selected, "zh", service.config.model) is None
        path.chmod(0o600)
        path.write_bytes(b"invalid")
        assert service.settings.wake_audio(selected, "zh", service.config.model) is None
    asyncio.run(run())


def test_user_can_interrupt_a_greeting_whose_caption_arrived_before_its_audio(tmp_path):
    from voice_fixtures import Provider, Socket

    async def run():
        runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
        service = runtime.voice
        service.config = config()

        class Live(Provider):
            async def send(self, raw):
                kind = json.loads(raw)["type"]
                if kind == "session.start":
                    self.queue.put_nowait({"type": "session.started"})
                elif kind == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 1}})

        provider = Live()
        packet = {"type": "session.output_audio.delta", "delta": base64.b64encode(b"\x00\x10" * 480).decode()}

        def greet():
            for event in [
                {"type": "session.output_transcript.delta", "delta": "Hello"},
                packet,
                {"type": "session.input_transcript.delta", "delta": "Wait", "start_ms": 1750, "end_ms": 2080},
                {"type": "session.output_transcript.delta", "delta": "Okay", "start_ms": 2400, "end_ms": 2600},
                packet,
            ]:
                provider.queue.put_nowait(event)

        class Client(Socket):
            async def send_json(self, item):
                await super().send_json(item)
                if item["type"] == "audio" and sum(e["type"] == "audio" for e in self.messages) == 2:
                    self.queue.put_nowait({"type": "stop"})

        client = Client(when_ready=greet)
        service.connector = lambda *args, **kwargs: provider
        owner = {"kind": "owner", "id": "owner", "session": runtime.store.create_owner_session()}
        principal = service.consume(service.ticket(owner)["ticket"])
        await asyncio.wait_for(service.run(client, principal, "en", wake_triggered=True), timeout=5)
        assert [m["turn_id"] for m in client.messages if m["type"] == "audio"] == [1, 2]
        assert sum(m["type"] == "interrupted" for m in client.messages) == 1

    asyncio.run(run())


def test_live_setup_separates_speech_and_backend_authority():
    protocol = OpenAILiveProtocol()
    protocol.language, protocol.wake_triggered = "zh", True
    instructions = voice_instructions(
        "Old saved Desk Companion persona.", "zh", "2026-11-07T12:00:00+08:00", "Asia/Hong_Kong"
    )
    session = protocol.setup(config(), instructions)["session"]
    assert (
        "Alice" in session["instructions"]
        and "Alice" in session["delegation"]["responses"]["instructions"]
    )
    assert "我在" in session["input"][-1]["content"][0]["text"]
    assert session["store"] is False and session["audio"]["format"]["rate"] == 24000
    assert session["delegation"]["responses"]["service_tier"] == "default"
    assert all(tool["type"] == "function" for tool in session["delegation"]["responses"]["tools"])
    assert not any(
        "confirm" in tool["name"] for tool in session["delegation"]["responses"]["tools"]
    )
    assert config().valid()


def test_audio_pacing_rejection_identifies_the_stream_and_preserves_provider_evidence():
    protocol = OpenAILiveProtocol()
    events = protocol.events({"type": "error", "error": {
        "type": "invalid_request_error", "code": "input_audio_rate_limit_exceeded", "param": "audio",
    }})
    assert events == [{"type": "error", "code": "VOICE_INPUT_RATE_LIMITED"}]
    assert protocol.failure["code"] == "input_audio_rate_limit_exceeded"


def test_live_voice_receipt_confirms_custom_voice_and_refuses_silent_substitution():
    custom = config()
    custom.voice = "voice_original"
    protocol = OpenAILiveProtocol()
    protocol.setup(custom, "Fixture")

    def started(voice):
        return {"type": "session.started", "session": {"audio": {"output": {"voice": voice}}}}

    assert protocol.events(started({"id": "voice_original"}))[0]["type"] == "ready"
    assert protocol.voice_confirmed is True
    assert protocol.events(started("marin"))[0]["code"] == "VOICE_SELECTION_MISMATCH"
    assert protocol.voice_confirmed is False
    unconfirmed = OpenAILiveProtocol()
    unconfirmed.setup(custom, "Fixture")
    assert unconfirmed.events({"type": "session.started"})[0]["type"] == "ready"
    assert unconfirmed.voice_confirmed is None


def test_live_backend_completion_never_claims_speech_completion_and_dedupes():
    now = [10.0]
    protocol = OpenAILiveProtocol(clock=lambda: now[0])

    def nested(event):
        return {"type": "response.event", "delegation_id": "one", "event": event}

    protocol.events(nested({"type": "response.created", "response": {"id": "r1"}}))
    call = {
        "type": "response.output_item.done",
        "item": {
            "id": "i1",
            "type": "function_call",
            "call_id": "c1",
            "name": "calendar_query",
            "arguments": "{}",
        },
    }
    first = protocol.events(nested(call))
    assert len(first) == 1 and first[0]["response_id"] == "r1"
    assert protocol.events(nested(call)) == []
    done = nested(
        {
            "type": "response.completed",
            "response": {
                "id": "r1",
                "status": "completed",
                "output": [],
                "usage": {"input_tokens": 10, "output_tokens": 3},
            },
        }
    )
    protocol.last_output, protocol.caption_group_open = 8, True
    result = protocol.events(done)
    assert not any(e["type"] == "turn_complete" for e in result)
    now[0] = 15
    assert protocol.poll() is None  # Earlier acknowledgment is not a delivered answer.
    protocol.events(done)
    assert protocol.usage_snapshot()["backend_input_tokens"] == 10
    protocol.events({"type": "session.output_transcript.delta", "delta": "Two meetings."})
    now[0] = 17
    assert protocol.poll()["boundary"] == "local_caption_group"
    assert protocol.poll() is None
    output = protocol.result(first[0], {"saved": False})
    assert output[0]["type"] == "response.item.create"


def test_late_input_fragments_after_standby_cannot_recomplete_the_previous_answer():
    now = [2.0]
    model = OpenAILiveProtocol(clock=lambda: now[0])
    model.events({"type": "session.output_transcript.delta", "delta": "Five."})
    now[0] = 4
    assert model.poll()["type"] == "turn_complete"
    model.events({"type": "session.paused"})
    now[0] = 95
    model.events({"type": "session.resumed"})
    for fragment in ["Now add", " six."]:
        model.events({"type": "session.input_transcript.delta", "delta": fragment})
        now[0] += 3
        assert model.poll() is None
    model.events({"type": "session.output_transcript.delta", "delta": "Eleven."})
    now[0] += 2
    assert model.poll()["type"] == "turn_complete"
    assert model.poll() is None


def test_live_duration_snapshots_replace_and_finalization_is_explicit():
    protocol = OpenAILiveProtocol()
    for seconds in [12, 15, 12]:
        protocol.events({"type": "session.usage.updated", "usage": {"seconds": seconds}})
    assert protocol.usage_snapshot()["voice_seconds"] == 15
    assert protocol.usage_snapshot()["finalization_confirmed"] == 0
    protocol.events(
        {"type": "session.closed", "usage": {"seconds": 16}, "reason": "close_requested"}
    )
    assert protocol.usage_snapshot()["voice_seconds"] == 16
    assert protocol.usage_snapshot()["finalization_confirmed"] == 1


def test_client_lost_before_ready_still_finalizes_the_provider(tmp_path):
    async def run():
        from starlette import websockets as starlette_websockets

        runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
        service = runtime.voice
        service.config = config()

        class Client:
            async def send_json(self, _):
                raise getattr(starlette_websockets, "WebSocketDisconnected", RuntimeError)(
                    "client closed"
                )

            async def iter_text(self):
                await asyncio.Event().wait()
                yield ""

            async def close(self):
                pass

        class Provider:
            def __init__(self):
                self.queue = asyncio.Queue()
                self.sent = []

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                pass

            def __aiter__(self):
                async def receive():
                    while True:
                        value = await self.queue.get()
                        yield json.dumps(value)
                        if value["type"] == "session.closed":
                            return

                return receive()

            async def send(self, raw):
                value = json.loads(raw)
                self.sent.append(value)
                if value["type"] == "session.start":
                    await self.queue.put({"type": "session.started"})
                elif value["type"] == "session.close":
                    await self.queue.put({"type": "session.closed", "usage": {"seconds": 2}})

        provider = Provider()
        service.connector = lambda *a, **k: provider
        owner = {"kind": "owner", "id": "owner", "session": runtime.store.create_owner_session()}
        principal = service.consume(service.ticket(owner)["ticket"])
        await asyncio.wait_for(
            service.run(Client(), principal, "en", wake_triggered=True), timeout=4
        )
        assert not service.active
        assert [value["type"] for value in provider.sent] == ["session.start", "session.close"]
        with runtime.store.connection() as db:
            receipt = json.loads(
                db.execute("select details from records where action='voice_session'").fetchone()[0]
            )
        assert receipt["usage"]["finalization_confirmed"] == 1
        assert receipt["failure"] == {"code": "VOICE_CLIENT_DISCONNECTED", "phase": "startup"}

    asyncio.run(run())


def test_live_configuration_error_keeps_only_safe_diagnostic_identifiers():
    protocol = OpenAILiveProtocol()
    events = protocol.events(
        {
            "type": "error",
            "error": {
                "type": "invalid_request_error",
                "code": "invalid_function_parameters",
                "param": "session.delegation.responses.tools[2].parameters",
                "message": "PRIVATE_OWNER_INPUT must not be recorded",
            },
        }
    )
    assert events == [{"type": "error", "code": "VOICE_CONFIGURATION_REJECTED"}]
    assert protocol.failure["code"] == "invalid_function_parameters"
    assert "message" not in protocol.failure
    protocol.events({"type": "error", "error": {"param": "private content with spaces"}})
    assert protocol.failure == {}


def test_live_silence_and_fragments_do_not_invent_a_provider_final():
    protocol = OpenAILiveProtocol()
    assert (
        protocol.events(
            {"type": "session.output_audio.delta", "delta": base64.b64encode(bytes(2400)).decode()}
        )
        == []
    )
    event = protocol.events({"type": "session.input_transcript.delta", "delta": "Alice"})[0]
    assert event["final"] is False and event["boundary"] == "unfinalized"
    protocol.closing = True
    assert protocol.events({"type": "session.input_transcript.delta", "delta": "late"}) == []


def test_live_preserves_brief_pcm_pauses_without_extending_idle_speech():
    clock = [10.0]
    p = OpenAILiveProtocol(clock=lambda: clock[0])
    silence = {
        "type": "session.output_audio.delta",
        "delta": base64.b64encode(bytes(2400)).decode(),
    }
    speech = {**silence, "delta": base64.b64encode(b"\x10\x00" * 1200).decode()}
    assert p.events(speech)[0]["type"] == "audio"
    clock[0] += 0.1
    assert p.events(silence)[0]["type"] == "audio"
    assert p.last_output == 10.0
    clock[0] += 0.3
    assert p.events(silence) == []


@pytest.mark.parametrize("finish", ["stop", "idle", "ungrounded"])
def test_live_service_drains_final_usage_before_releasing_slot(tmp_path, monkeypatch, finish):
    async def run():
        runtime = create_app(tmp_path, password="fictional", scheduler=False).state.runtime
        service = runtime.voice
        service.config = config()
        if finish == "stop":
            service.settings.register(
                VoiceRegistration(
                    expected_version=1,
                    id="voice_fixture",
                    name="Original Alice",
                    description="A clear original adult voice.",
                ),
                "voice-register",
            )
            service.settings.select(
                VoiceSelection(
                    expected_version=2,
                    voice="voice_fixture",
                    delivery="Natural connected Mandarin and Cantonese.",
                ),
                "voice-select",
            )
        client_ready = asyncio.Event()
        transcript_processed = asyncio.Event()
        clock = [0.0]
        if finish == "idle":
            import desk.voice as voice_module

            monkeypatch.setattr(voice_module, "time", SimpleNamespace(monotonic=lambda: clock[0]))

        class Client:
            sent = []

            async def send_json(self, event):
                self.sent.append(event)
                if event["type"] == "ready":
                    client_ready.set()

            async def iter_text(self):
                await client_ready.wait()
                yield json.dumps({"type": "input_started"})
                if finish == "idle":
                    clock[0] = 61.0
                    await asyncio.Event().wait()
                else:
                    if finish == "ungrounded":
                        await transcript_processed.wait()
                    yield json.dumps({"type": "stop"})

            async def close(self):
                pass

        class Provider:
            def __init__(self):
                self.queue, self.sent = asyncio.Queue(), []

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                pass

            def __aiter__(self):
                async def receive():
                    while True:
                        event = await self.queue.get()
                        yield json.dumps(event)
                        if event["type"] == "session.output_transcript.delta":
                            transcript_processed.set()
                        if event["type"] == "session.closed":
                            return

                return receive()

            async def send(self, body):
                value = json.loads(body)
                self.sent.append(value)
                if value["type"] == "session.start":
                    await self.queue.put({"type": "session.started"})
                    await self.queue.put({"type": "session.usage.updated", "usage": {"seconds": 1}})
                    if finish == "ungrounded":
                        await self.queue.put(
                            {
                                "type": "session.input_transcript.delta",
                                "delta": "How many meetings are scheduled tomorrow?",
                                "start_ms": 100,
                                "end_ms": 900,
                            }
                        )
                        await self.queue.put(
                            {
                                "type": "session.output_transcript.delta",
                                "delta": "Your calendar is empty.",
                                "start_ms": 1000,
                                "end_ms": 1500,
                            }
                        )
                elif value["type"] == "session.close":
                    await self.queue.put({"type": "session.closed", "usage": {"seconds": 2}})

        provider = Provider()
        service.connector = lambda *_args, **_kwargs: provider
        owner = {"kind": "owner", "id": "owner", "session": runtime.store.create_owner_session()}
        principal = service.consume(service.ticket(owner)["ticket"])
        await asyncio.wait_for(service.run(Client(), principal, "en"), timeout=5)
        assert not service.active and provider.sent[-1]["type"] == "session.close"
        setup = provider.sent[0]["session"]
        assert setup["audio"]["output"]["voice"] == (
            {"id": "voice_fixture"} if finish == "stop" else "marin"
        )
        tools = setup["delegation"]["responses"]["tools"]
        # Owner Live can search Shopify and review the latest offer. The
        # dedicated test merchant and flight tools follow their enrollment.
        voice_capabilities = set(CAPABILITIES) - {
            "live_flight_search",
            "sandbox_flight_quote",
            "sandbox_shop_quote",
            "sandbox_shop_search",
            "sandbox_shop_revise",
            "booked_flight_calendar_draft",
            "revisit_flight_shortlist",
        }
        assert len(tools) == len(voice_capabilities)
        assert {tool["name"] for tool in tools} == voice_capabilities
        assert {"weather_query", "browser_research_draft", "browser_research_status", "flight_purchase_review"} <= {
            tool["name"] for tool in tools
        }
        if finish == "stop":
            assert "A clear original adult voice." in setup["instructions"]
            assert "Natural connected Mandarin and Cantonese." in setup["instructions"]
        assert service.config.voice == "marin"  # The default provider configuration stays intact.
        if finish == "ungrounded":
            history = next(iter(service.conversations.entries.values())).items
            assert [item["role"] for item in history] == ["user"]
            assert not any(event.get("text") == "Your calendar is empty." for event in Client.sent)
        assert not any(x["type"] == "error" for x in Client.sent)
        if finish == "idle":
            assert any(x.get("reason") == "idle" for x in Client.sent)
        assert not any(x["type"] == "input_started" for x in provider.sent)
        with runtime.store.connection() as db:
            receipt = json.loads(
                db.execute("SELECT details FROM records WHERE action='voice_session'").fetchone()[0]
            )
        assert (
            receipt["usage"]["voice_seconds"] == 2
            and receipt["usage"]["finalization_confirmed"] == 1
        )

    asyncio.run(run())


def test_closed_without_final_duration_or_backend_usage_stays_unreconciled():
    protocol = OpenAILiveProtocol()
    protocol.events({"type": "session.usage.updated", "usage": {"seconds": 12}})
    protocol.events({"type": "session.closed"})
    assert protocol.finalized.is_set()
    assert protocol.usage_snapshot()["voice_seconds"] == 12
    assert protocol.usage_snapshot()["finalization_confirmed"] == 0
    protocol = OpenAILiveProtocol()
    protocol.events(
        {
            "type": "response.event",
            "delegation_id": "d",
            "event": {"type": "response.created", "response": {"id": "r"}},
        }
    )
    protocol.events(
        {
            "type": "response.event",
            "delegation_id": "d",
            "event": {
                "type": "response.completed",
                "response": {"id": "r", "status": "completed", "output": []},
            },
        }
    )
    assert protocol.usage_snapshot()["backend_receipts_complete"] == 0


def test_live_requested_model_and_optional_duration_receipt(monkeypatch):
    from dataclasses import replace
    from desk.provider_policy import DEFAULT_OPENAI_LIVE_MODEL, OPENAI_LIVE_MODELS

    monkeypatch.delenv("DESK_VOICE_MODEL", raising=False)
    monkeypatch.setenv("DESK_VOICE_PROVIDER", "openai_live")
    assert VoiceConfig.environment().model == DEFAULT_OPENAI_LIVE_MODEL == "gpt-live-1.2"
    assert OPENAI_LIVE_MODELS == ("gpt-live-1.2",)
    for version in OPENAI_LIVE_MODELS:
        cfg = replace(config(), model=version)
        assert cfg.valid()
        protocol = OpenAILiveProtocol()
        body = protocol.setup(cfg, "test")["session"]
        assert body["model"] == version
        assert "wake_policy" not in body and "idle_timeout_s" not in body
        assert protocol.events({"type":"session.started","session":{"model":version}})[0]["model"] == version
        assert protocol.events({"type":"session.started","session":{"model":"unexpected"}})[0]["code"] == "VOICE_MODEL_MISMATCH"
        protocol.events({"type":"session.usage.updated","usage":{"seconds":5,"active_seconds":6,"paused_seconds":0}})
        assert "voice_active_seconds" not in protocol.usage_snapshot()
        protocol.events({"type":"session.closed","usage":{"seconds":8,"active_seconds":8,"paused_seconds":0}})
        assert protocol.usage_snapshot()["voice_active_seconds"] == 8
        assert protocol.usage_snapshot()["voice_paused_seconds"] == 0
        assert protocol.usage_snapshot()["finalization_confirmed"] == 1


def test_an_unheard_acknowledgement_does_not_cancel_the_rest_of_a_spoken_trip():
    p = OpenAILiveProtocol()
    def input_words(text, start, end):
        return p.events({"type": "session.input_transcript.delta",
                         "delta": text, "start_ms": start, "end_ms": end})[0]
    first = input_words("我先演练买机票，从香港飞羽田", 1000, 6800)
    p.events({"type": "session.output_transcript.delta",
              "delta": "好", "start_ms": 6800, "end_ms": 7000})
    p.withhold_phrase()
    detail = input_words("一个人，单程，要托运二十公斤的行李", 7900, 9800)
    assert first["caption_group"] == detail["caption_group"]
    assert "羽田" in p.input_words and "托运二十公斤" in p.input_words
    later = input_words("换个话题", 13200, 13600)
    assert later["caption_group"] != first["caption_group"] and p.input_words == "换个话题"


@pytest.mark.parametrize("late_tail", [False, True, "continuous", "stop_during_gap"])
@pytest.mark.parametrize("supplier", ["letsfg", "nuitee"])
def test_complete_spoken_flight_releases_only_the_full_grounded_reply(tmp_path, monkeypatch, late_tail, supplier):
    from datetime import datetime, timezone

    from desk.flight_booking.itinerary_text import expects_fare_lookup
    from voice_fixtures import Provider, Socket

    wanted = "嗯，十二月十号香港飞羽田，一个人，二十公斤行李"
    assert expects_fare_lookup(wanted)
    assert not expects_fare_lookup("帮我查一下机票")
    assert not expects_fare_lookup("别查票，十二月十号香港飞羽田只是计划")
    assert not expects_fare_lookup("十二月十号香港飞羽田，东京那天的天气怎样")

    async def run():
        monkeypatch.setenv("DESK_TRAVEL_SUPPLIER", supplier)
        runtime = create_app(
            tmp_path, password="fixture", scheduler=False,
            clock=lambda: datetime(2026, 12, 6, tzinfo=timezone.utc),
        ).state.runtime
        if supplier == "nuitee":
            runtime.live_flight_checkouts.production_rates.keys = {"private": "prod_" + "p" * 22}
        else:
            runtime.letsfg_auth.account = lambda: {"connected": True, "version": "active"}
        def start_market(*args, **kwargs):
            assert kwargs["start_only"]
            return {"state": "searching", "market": {"destination": ["HND"]}, "choices": []}
        runtime.live_flight_checkouts.start_market = start_market
        service = runtime.voice
        service.config = config()

        def packet(value):
            return {"type": "session.output_audio.delta", "delta": base64.b64encode(value * 480).decode()}

        lead, tail, full = packet(b"\x10\x10"), packet(b"\x11\x10"), packet(b"\x12\x10")
        quiet = packet(b"\x00\x00")
        args = {"origin": ["HKG"], "destination": ["HND"], "departure": "2026-12-10", "checked_bag_kg": 20}

        class Live(Provider):
            async def send(self, raw):
                event = json.loads(raw)
                if event["type"] == "session.start":
                    self.queue.put_nowait({"type": "session.started"})
                elif event["type"] == "response.item.create":
                    if late_tail in ("continuous", "stop_during_gap"):
                        # 1.2 joins the result to a still-speaking acknowledgement
                        # if response.create arrives before the first natural gap.
                        self.queue.put_nowait(tail)
                        self.awaiting_gap = True
                        if late_tail == "stop_during_gap":
                            asyncio.get_running_loop().call_later(0.02, client.queue.put_nowait, {"type": "stop"})
                            return

                        def quiet_gap():
                            self.awaiting_gap = False
                            for _ in range(11):
                                self.queue.put_nowait(quiet)

                        asyncio.get_running_loop().call_later(0.06, quiet_gap)
                        return
                    if late_tail:
                        # The real tool returned between "我来" and "查查".
                        # One 20ms pause is insufficient to start a new phrase.
                        self.queue.put_nowait(quiet)
                        self.queue.put_nowait({
                            "type": "session.output_transcript.delta", "delta": "查查哦。",
                            "start_ms": 1550, "end_ms": 1640,
                        })
                        self.queue.put_nowait(tail)
                        for _ in range(11):
                            self.queue.put_nowait(quiet)
                    self.queue.put_nowait({
                        "type": "session.output_transcript.delta", "delta": "我正在查航班。先查到的会显示在卡片上。",
                        "start_ms": 1900, "end_ms": 2350,
                    })
                    self.queue.put_nowait(full)
                elif event["type"] == "response.create" and late_tail in ("continuous", "stop_during_gap"):
                    self.resumed_too_early = self.awaiting_gap
                    self.queue.put_nowait({
                        "type": "session.output_transcript.delta", "delta": "我正在查航班。先查到的会显示在卡片上。",
                        "start_ms": 1900, "end_ms": 2350,
                    })
                    self.queue.put_nowait(full)
                elif event["type"] == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 2}})

        provider = Live()
        def play():
            if late_tail:
                provider.queue.put_nowait(quiet)
            provider.queue.put_nowait({
                "type": "session.input_transcript.delta", "delta": wanted, "start_ms": 100, "end_ms": 1300,
            })
            provider.queue.put_nowait(lead)
            provider.queue.put_nowait({
                "type": "session.output_transcript.delta", "delta": "我来", "start_ms": 1400, "end_ms": 1550,
            })
            events = [
                {"type": "response.created", "response": {"id": "resp_fare"}},
                {"type": "response.function_call_arguments.done", "name": "live_flight_search",
                 "arguments": json.dumps(args), "call_id": "call_fare", "response_id": "resp_fare"},
            ]
            for event in events:
                provider.queue.put_nowait({"type": "response.event", "delegation_id": "dlg", "event": event})
            provider.queue.put_nowait(tail)
            provider.queue.put_nowait({"type": "response.event", "delegation_id": "dlg", "event": {
                "type": "response.completed", "response": {"id": "resp_fare", "status": "completed",
                    "usage": {"input_tokens": 1, "output_tokens": 1}},
            }})

        class Client(Socket):
            async def send_json(self, item):
                await super().send_json(item)
                if item["type"] == "audio" and item["audio"] == full["delta"]:
                    self.queue.put_nowait({"type": "stop"})

        client = Client(when_ready=play)
        service.connector = lambda *args, **kwargs: provider
        owner = {"kind": "owner", "id": "owner", "session": runtime.store.create_owner_session()}
        principal = service.consume(service.ticket(owner)["ticket"])
        await asyncio.wait_for(service.run(client, principal, "zh"), timeout=6)
        if late_tail == "stop_during_gap":
            assert not hasattr(provider, "resumed_too_early")
            assert not [m for m in client.messages if m["type"] == "audio"]
            assert not service.active
            return
        if late_tail == "continuous":
            assert not provider.resumed_too_early
        assert [m["audio"] for m in client.messages if m["type"] == "audio"] == [full["delta"]]
        card, = [m for m in client.messages if m["type"] == "flight_checkout"]
        spoken, = [m for m in client.messages if m["type"] == "transcript" and m["role"] == "user"]
        assert card["caption_group"] == spoken["caption_group"]
        captions = [m["text"] for m in client.messages if m["type"] == "transcript" and m["role"] == "assistant"]
        assert all("我来" not in text and "查查哦" not in text for text in captions)
        assert any("我正在查航班。" in text for text in captions)

    asyncio.run(run())
