"""The Live upgrade should reach the wire without altering tool authority or wake identity."""

import asyncio
import json
from dataclasses import replace

import pytest
from pydantic import ValidationError

from desk.app import create_app
from desk.openai_live import OPENAI_LIVE_ENDPOINT, OpenAILiveProtocol
from desk.store import DomainError
from desk.voice import VoiceConfig
from desk.voice_turns import VoiceTurns
from desk.workspace_data import PreferencesUpdate
from voice_fixtures import Provider, Socket


def live():
    return VoiceConfig("openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fixture", "marin")


@pytest.mark.parametrize("tool", ["review_current_offer", "public_shop_search"])
def test_verified_test_panel_ends_wait_even_if_live_stops_after_the_preamble(tool):
    now = [0.0]
    turns = VoiceTurns(clock=lambda: now[0])
    turns.continuous_speech = True
    turns.transcript("那就用测试卡吧")
    turns.end(750)
    turns.audio()
    turns.tool("test", tool)
    turns.delivered(1, "test", {"review_ready": True, "state": "review", "saved": False})
    assert turns.review_waiting(1) == {"type": "turn_review", "turn_id": 1}
    now[0] = 61
    assert turns.poll() is None
    assert turns.current.post_tool_played_ms is None
    assert not turns.current.progress_at
    turns.tool("different", tool)
    turns.delivered(1, "different", {"state": "offers", "saved": False})
    assert not turns.review_waiting(1)
    now[0] = 130
    assert turns.poll()["code"] == "VOICE_TURN_TIMEOUT"


@pytest.mark.parametrize("stored", ["", "gpt-live-1", "gpt-live-1.1", "gpt-live-1.2"])
def test_live_upgrade_normalizes_only_known_earlier_service_settings(monkeypatch, stored):
    monkeypatch.setenv("DESK_VOICE_PROVIDER", "openai_live")
    monkeypatch.setenv("DESK_VOICE_MODEL", stored)
    monkeypatch.setenv("DESK_VOICE_API_KEY", "fixture")
    monkeypatch.delenv("DESK_OPENAI_CREDENTIAL_FILE", raising=False)
    cfg = VoiceConfig.environment()
    assert cfg.model == "gpt-live-1.2" and cfg.valid()
    assert not replace(cfg, model="gpt-live-1.1").valid()
    monkeypatch.setenv("DESK_VOICE_MODEL", "gpt-live-1.2-unknown")
    assert not VoiceConfig.environment().valid()
    monkeypatch.setenv("DESK_VOICE_PROVIDER", "openai_realtime")
    monkeypatch.setenv("DESK_VOICE_MODEL", "gpt-realtime-2.1")
    assert VoiceConfig.environment().model == "gpt-realtime-2.1"


@pytest.mark.parametrize("timing", ["low", "medium", "high"])
def test_live_start_readback_and_update_boundary(timing):
    p = OpenAILiveProtocol()
    p.speech_eagerness = timing
    body = p.setup(live(), "Keep the supplied evidence")["session"]
    assert body["model"] == "gpt-live-1.2" and body["speech_eagerness"] == timing
    assert body["store"] is False and body["audio"]["format"] == {"type": "audio/pcm", "rate": 24000}
    backend = body["delegation"]["responses"]
    assert backend["model"] == "gpt-6.2-sol" and not backend.get("include_input_audio")
    assert backend["parallel_tool_calls"] is False
    assert not any(t["name"] in {"order_submit", "purchase", "payment_confirm"} for t in backend["tools"])
    assert "speech_eagerness" not in p.instructions_update("next")["session"]
    assert p.events({"type": "session.started", "session": {"model": "gpt-live-1.1"}})[0]["code"] == "VOICE_MODEL_MISMATCH"
    assert p.confirmed_model is None
    ok = {"type": "session.started", "session": {"model": body["model"], "speech_eagerness": timing}}
    assert p.events(ok)[0]["type"] == "ready"
    assert p.confirmed_model == "gpt-live-1.2" and p.confirmed_eagerness == timing


def test_unconfirmed_model_or_mismatched_timing_is_not_reported_as_applied():
    p = OpenAILiveProtocol()
    p.setup(live(), "hello")
    assert p.events({"type": "session.started", "session": {"model": "gpt-live-1.2",
                      "speech_eagerness": "low"}})[0]["code"] == "VOICE_CONFIGURATION_REJECTED"
    assert p.confirmed_model is None and p.confirmed_eagerness is None
    p.events({"type": "session.started"})
    assert p.confirmed_model is None and p.confirmed_eagerness is None


def test_live_uses_one_silent_update_for_a_responses_delegation_not_its_continuations():
    p = OpenAILiveProtocol()
    config = p.setup(live(), "fixture")["session"]
    assert config["delegation"]["acknowledgement_delay_ms"] == 800
    p.events({"type": "session.started", "session": config})

    def created(delegation, response):
        events = p.events({"type": "response.event", "delegation_id": delegation,
                           "event": {"type": "response.created", "response": {"id": response}}})
        if not p.closing:
            assert events[-1] == {"type": "state", "state": "thinking"}
        return [event for event in events if event["type"] == "silent_delegation"]

    event, = created("first", "one")
    wire = event["wire"]
    assert event["type"] == "silent_delegation"
    assert wire["type"] == "session.thinking.append" and wire["content"] == ""
    assert wire["delegation_id"] is None
    assert not created("first", "one")
    assert not created("first", "two")
    assert not p.events({"type": "session.thinking.appended", "client_event_id": "unrelated"})
    assert p.silent_acknowledgements == 0
    assert not p.events({"type": "session.thinking.appended", "client_event_id": wire["event_id"]})
    assert not p.events({"type": "session.thinking.appended", "client_event_id": wire["event_id"]})
    assert p.silent_acknowledgements == 1
    assert created("second", "three")[0]["wire"]["event_id"] != wire["event_id"]
    p.closing = True
    assert not created("third", "four")


def test_timing_preference_survives_old_clients_and_cannot_change_during_replay(tmp_path):
    runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    original = runtime.data.preferences()
    assert original["speech_eagerness"] == "medium"
    with pytest.raises(ValidationError):
        PreferencesUpdate(expected_version=1, preferences={"speech_eagerness": "immediate"})
    change = PreferencesUpdate(expected_version=original["version"], preferences={"speech_eagerness": "low"})
    with pytest.raises(DomainError, match="OWNER_REQUIRED"):
        runtime.data.update(change, "denied", owner=False)
    result = runtime.data.update(change, "choose", owner=True)
    assert runtime.data.update(change, "choose", owner=True) == result
    other = PreferencesUpdate(expected_version=result["version"], preferences={"tone": "warm"})
    assert runtime.data.update(other, "old-client", owner=False)["speech_eagerness"] == "low"
    assert runtime.data.preferences()["speech_eagerness"] == "low"
    assert runtime.voice.settings.current()["version"] == 1


def test_service_sends_saved_timing_and_records_only_acknowledged_configuration(tmp_path):
    async def run():
        runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
        service = runtime.voice
        service.config = live()
        runtime.data.update(PreferencesUpdate(expected_version=1, preferences={"speech_eagerness": "low"}), "p")
        seen = []

        class Echo(Provider):
            async def send(self, data):
                packet = json.loads(data)
                if packet["type"] == "session.start":
                    session = packet["session"]
                    seen.append(session["speech_eagerness"])
                    runtime.data.update(
                        PreferencesUpdate(expected_version=2, preferences={"speech_eagerness": "high"}),
                        "next-call",
                    )
                    await self.queue.put({"type": "session.started", "session": {
                        "model": session["model"], "speech_eagerness": session["speech_eagerness"],
                        "audio": session["audio"]}})
                elif packet["type"] == "session.close":
                    await self.queue.put({"type": "session.closed", "usage": {"seconds": 1}})

        provider = Echo()
        service.connector = lambda *a, **kw: provider
        owner = {"kind": "owner", "session": runtime.store.create_owner_session()}
        socket = Socket()
        principal = service.consume(service.ticket(owner)["ticket"])
        await asyncio.wait_for(service.run(socket, principal, "zh"), timeout=6)
        assert seen == ["low"]
        assert runtime.data.preferences()["speech_eagerness"] == "high"
        with runtime.store.connection() as db:
            receipt = json.loads(db.execute("SELECT details FROM records WHERE action='voice_session'").fetchone()[0])
        assert receipt["live_session"] == {
            "model": "gpt-live-1.2", "speech_eagerness": "low", "silent_updates_confirmed": 0,
        }

    asyncio.run(run())
