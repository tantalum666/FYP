"""Protocol boundaries of the WebRTC path, without a cloud or hardware device."""

import asyncio
from dataclasses import replace
import json
import time

import pytest
from fastapi.testclient import TestClient

from desk.app import COOKIE, create_app
from desk.live_rtc import RtcCall, RtcOffer, Sideband
from desk.openai_live import OPENAI_LIVE_ENDPOINT, OpenAILiveProtocol
from desk.openai_spend import voice_estimate
from desk.store import DomainError
from desk.voice import VoiceConfig
from desk.voice_settings import VoiceSelection
from desk.workspace_data import PreferencesUpdate

OFFER = "v=0\r\nm=audio 9 RTP\r\nm=video 9 RTP\r\nm=application 9 SCTP\r\n"
ANSWER = OFFER + "a=private-answer\r\n"
PATH = "/api/voice/webrtc"
HEADERS = {"X-Desk-Request": "1"}
SID = "live_mock"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_LIVE_WEBRTC", "1")
    app = create_app(tmp_path, password="fixture", scheduler=False, commerce_worker=False)
    rt = app.state.runtime
    rt.voice.config = VoiceConfig(
        "openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fixture", "marin"
    )
    client = TestClient(app)
    principal = {"kind": "owner", "session": rt.store.create_owner_session()}
    client.cookies.set(COOKIE, principal["session"])
    prepared = []

    async def post(config, body):
        prepared.append(body)
        return {
            "id": "private-id",
            "transport": {"sdp": ANSWER, "type": "webrtc"},
            "expires_at": int(time.time() + 600),
        }

    rt.voice.rtc.post = post
    return client, rt, principal, prepared


def get_ticket(client):
    return client.post(PATH, headers=HEADERS, json={"sdp": OFFER, "language": "zh"})


def take(rt, principal, key, **kwargs):
    return rt.voice.rtc.take(
        key,
        principal,
        rt.voice.settings.current(),
        rt.data.preferences(),
        kwargs.get("language", "zh"),
    )


def test_prepare_is_not_a_call_or_a_grant(desk):
    c, rt, principal, prep = desk
    assert get_ticket(TestClient(c.app)).status_code == 401
    assert c.post(PATH, headers=HEADERS, json={"sdp": "bad", "language": "zh"}).status_code == 422
    assert not prep
    response = get_ticket(c)
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert set(response.json()) == {"token", "expires_in", "video"}
    assert not any(key in response.text for key in ("private-id", "private-answer", "fixture"))
    assert response.json()["video"] and not rt.voice.active
    assert not rt.voice.tickets
    assert prep[0]["transport"] == {"type": "webrtc", "sdp": OFFER, "dcid": 4}
    settings = prep[0]["session"]
    assert settings["model"] == "gpt-live-1.2" and settings["wake_policy"]["type"] == "speech"
    # An actual flight and room lookup took over 17 seconds. Even after the
    # delegate finishes a paused session cannot speak until someone talks.
    from desk.voice_turns import LIVE_WAIT_SECONDS
    assert settings["idle_timeout_s"] == LIVE_WAIT_SECONDS == 60 and settings["store"] is False
    assert settings["input"] == [] and settings["delegation"]["responses"]["tools"] == []
    assert settings["client"]["data_channel"]["allowed_client_events"] == ["session.close"]
    key = response.json()["token"]
    assert not take(rt, {"kind": "agent"}, key)
    assert not take(rt, {"kind": "owner", "session": rt.store.create_owner_session()}, key)
    assert take(rt, principal, key).sdp == ANSWER
    assert take(rt, principal, key) is None
    with rt.store.connection() as db:
        assert (
            db.execute("select count(*) from records where action='voice_session'").fetchone()[0]
            == 0
        )


def test_changed_voice_or_preference_and_expiry_invalidate_before_activation(desk):
    c, rt, principal, _ = desk
    token = get_ticket(c).json()["token"]
    rt.voice.rtc.tickets[token] = replace(rt.voice.rtc.tickets[token], expires=0)
    assert not take(rt, principal, token)
    assert not take(rt, principal, get_ticket(c).json()["token"], language="en")
    token = get_ticket(c).json()["token"]
    rt.voice.settings.select(VoiceSelection(expected_version=1, voice="tanyang"), "change-voice")
    assert not take(rt, principal, token)
    token = get_ticket(c).json()["token"]
    prefs = rt.data.preferences()
    version = prefs.pop("version")
    prefs["voice_webrtc"] = False
    update = PreferencesUpdate(expected_version=version, preferences=prefs)
    with pytest.raises(DomainError, match="OWNER_REQUIRED"):
        rt.data.update(update, "paired", owner=False)
    rt.data.update(update, "saved")
    assert not take(rt, principal, token)
    assert get_ticket(c).status_code == 403
    prefs.pop("voice_webrtc")
    rt.data.update(PreferencesUpdate(expected_version=version + 1, preferences=prefs), "old-client")
    assert not rt.data.preferences()["voice_webrtc"]


def test_revoked_while_preparing_cannot_return_a_handle(desk):
    _, rt, principal, _ = desk
    original = rt.voice.rtc.post

    async def revoke(*args):
        reply = await original(*args)
        with rt.store.connection(write=True) as db:
            db.execute("delete from sessions")
        return reply

    rt.voice.rtc.post = revoke
    with pytest.raises(DomainError):
        asyncio.run(rt.voice.rtc.prepare(RtcOffer(sdp=OFFER, language="en"), principal["session"]))
    assert not rt.voice.rtc.tickets and not rt.voice.rtc.pending


class Wire:
    def __init__(self, settings, *, replay=True):
        self.settings = {"id": SID, **settings}
        self.events = asyncio.Queue()
        self.sent = []
        if replay:
            self.put({"type": "session.started", "session": self.settings})

    def put(self, value):
        self.events.put_nowait(json.dumps(value))

    async def recv(self):
        return await self.events.get()

    async def send(self, raw):
        event = json.loads(raw)
        self.sent.append(event)
        if event["type"] == "session.update":
            self.put(
                {
                    "type": "session.updated",
                    "session": self.settings,
                    "client_event_id": event["event_id"],
                }
            )


def test_silent_shutdown_has_no_unprocessed_voice_injections(desk):
    c, rt, principal, requests = desk
    item = take(rt, principal, get_ticket(c).json()["token"])
    wire = Wire(requests[0]["session"])
    side = Sideband(wire, RtcCall(item, voice_style="private speaking preference"))

    async def run():
        await side.bind(SID, rt.voice.config)
        proto = OpenAILiveProtocol()
        proto.initial_items = [{"role": "user", "content": [{"text": "previous turn"}]}]
        await side.send(json.dumps(proto.setup(rt.voice.config, "private prompt")))
        await side.send(json.dumps({"type": "session.close"}))
        wire.put({"type": "session.input_audio.append", "audio": "AAAA"})
        wire.put({"type": "session.closed", "usage": {"seconds": 15}})
        messages = [json.loads(e) async for e in side]
        assert messages[-1]["type"] == "session.closed"
        assert [e["type"] for e in wire.sent] == ["session.update", "session.close"]

    asyncio.run(run())


@pytest.mark.parametrize("replay", [True, False])
def test_only_matching_receipt_can_reach_tools_and_history(desk, replay):
    c, rt, principal, requests = desk
    item = take(rt, principal, get_ticket(c).json()["token"])
    wire = Wire(requests[0]["session"], replay=replay)
    call = RtcCall(item, voice_style="private preference " + "平和自然。" * 120)
    side = Sideband(wire, call)

    async def execute():
        await side.bind(SID, rt.voice.config)
        assert len(wire.sent) == int(not replay)
        assert all(e["session"]["delegation"]["responses"] == {} for e in wire.sent)
        proto = OpenAILiveProtocol()
        proto.initial_items = [
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "private history"}],
            }
        ]
        await side.send(json.dumps(proto.setup(rt.voice.config, "private tool prompt")))
        assert "private" not in json.dumps(requests)
        assert "private history" in json.dumps(wire.sent) and "private tool prompt" in json.dumps(
            wire.sent
        )
        assert "private preference" not in json.dumps(wire.sent)
        assert not any(e["type"] == "session.instructions.append" for e in wire.sent)
        assert not any(e["type"] == "session.start" for e in wire.sent)
        with pytest.raises(DomainError):
            await side.send(json.dumps({"type": "session.input_audio.append", "audio": "AAAA"}))
        for e in [
            {"type": "session.input_audio.append", "audio": "AAAA"},
            {"type": "session.paused", "event_id": "s"},
            {"type": "session.paused", "event_id": "s"},
            {"type": "session.output_audio.delta", "delta": "EAE="},
            {"type": "session.resumed", "event_id": "r"},
            {"type": "response.event", "event_id": "one"},
            {"type": "response.event", "event_id": "one"},
            {
                "type": "session.closed",
                "usage": {
                    "seconds": 18,
                    "active_seconds": 12,
                    "paused_seconds": 6,
                    "video_seconds": 3,
                },
            },
        ]:
            wire.put(e)
        items = [json.loads(v) async for v in side]
        assert "private preference" in json.dumps(wire.sent)
        assert all(len(e.get("content", "").encode()) <= 500 for e in wire.sent)
        assert items[0]["type"] == "session.started"
        assert [e["type"] for e in items[-4:]] == [
            "session.paused",
            "session.resumed",
            "response.event",
            "session.closed",
        ]
        assert call.pauses == call.resumes == 1 and side.closed
        assert not any(t["type"].endswith("audio.delta") for t in items)
        proto.events(items[-1])
        usage = proto.usage_snapshot()
        assert usage["voice_video_seconds"] == 3 and usage["finalization_confirmed"]
        assert voice_estimate(usage, 18) == 17600  # No local pause clock, use the billable floor.

    asyncio.run(execute())


@pytest.mark.parametrize(
    "change", ["id", "instructions", "model", "store", "audio", "client", "delegation"]
)
def test_untrusted_session_hint_cannot_reach_another_call(desk, change):
    c, rt, principal, requests = desk
    item = take(rt, principal, get_ticket(c).json()["token"])
    wire = Wire(
        {
            **requests[0]["session"],
            change: {} if change in {"audio", "client", "delegation"} else "mismatch",
        }
    )
    side = Sideband(wire, RtcCall(item))
    with pytest.raises(DomainError, match="VOICE_RTC_UNVERIFIED"):
        asyncio.run(side.bind(SID, rt.voice.config))
    assert not wire.sent


@pytest.mark.parametrize(
    "field,patch",
    [
        ("client", {"data_channel": None}),
        (
            "client",
            {
                "data_channel": {
                    "allowed_client_events": ["session.close"],
                    "allowed_server_events": [{"type": "*"}],
                }
            },
        ),
        ("delegation", {"responses": []}),
        ("audio", {"output": None}),
    ],
)
def test_malformed_or_overbroad_data_channel_fails_closed(desk, field, patch):
    c, rt, principal, requests = desk
    item = take(rt, principal, get_ticket(c).json()["token"])
    wire = Wire({**requests[0]["session"], field: patch})
    with pytest.raises(DomainError, match="VOICE_RTC_UNVERIFIED"):
        asyncio.run(Sideband(wire, RtcCall(item)).bind(SID, rt.voice.config))
    assert not wire.sent


@pytest.mark.parametrize("identity", [SID, "live_any/other", "live_any?other", "live_", 1, None])
def test_preconnected_attachment_waits_for_a_valid_segment(desk, monkeypatch, identity):
    from types import SimpleNamespace
    from websockets.asyncio.client import ClientConnection
    from websockets.uri import parse_uri
    from desk import live_rtc

    client, rt, principal, requests = desk
    call = RtcCall(take(rt, principal, get_ticket(client).json()["token"]))
    wire = Wire(requests[0]["session"])
    tls = asyncio.Event()
    paths, sent = [], []

    async def receive():
        await tls.wait()
        assert not paths
        return json.dumps({"type": "rtc_started", "id": identity})

    async def answer(msg):
        sent.append(msg["type"])

    async def handshake(self, **kwargs):
        paths.append(self.protocol.uri.resource_name)

    class Connect:
        def __init__(self, url, **options):
            # Queued media can delay an otherwise valid Pong by 25 seconds.
            # A lost connection must still fail inside the turn budget.
            assert options["ping_timeout"] > 25
            assert 0 < options["ping_interval"] <= 20
            assert options["ping_interval"] + options["ping_timeout"] <= 60
            self.conn = object.__new__(options["create_connection"])
            self.conn.protocol = SimpleNamespace(uri=parse_uri(url))

        async def __aenter__(self):
            tls.set()
            await self.conn.handshake()
            return wire

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr(live_rtc, "ProviderWebSocketConnect", Connect)
    monkeypatch.setattr(ClientConnection, "handshake", handshake)

    async def open_call():
        async with call.connect(
            SimpleNamespace(receive_text=receive), answer, Connect, rt.voice.config, lambda: True
        ):
            assert identity == SID

    if identity == SID:
        asyncio.run(open_call())
        assert paths == [f"/v1/live/sessions/{SID}/attach"]
        assert wire.sent == [{"type": "session.close"}]
    else:
        with pytest.raises(DomainError, match="VOICE_RTC_FAILED"):
            asyncio.run(open_call())
        assert not paths and not wire.sent
    assert sent == ["rtc_answer"]


@pytest.mark.parametrize("shared", [True, False])
def test_software_write_after_camera_stays_pending_under_full_mode(desk, shared):
    from desk.permissions import PermissionChange
    from desk.tool_dispatch import ToolDispatcher
    from test_tool_dispatch import event

    _, rt, principal, _ = desk
    rt.permissions.change(PermissionChange(mode="full", expected_version=1), "full")

    async def run():
        dispatcher = ToolDispatcher(rt, "rtc-vision", principal=principal)
        dispatcher.review_only = shared
        try:
            dispatcher.submit(event())
            _, result = await asyncio.wait_for(dispatcher.results.get(), 3)
            assert ("authorization" in result) == (not shared)
            with rt.store.connection() as db:
                state = db.execute("SELECT state FROM assistant_proposals").fetchone()[0]
                assert state == ("pending" if shared else "confirmed")
            assert rt.permissions.snapshot()["mode"] == "full"
        finally:
            await dispatcher.close()

    asyncio.run(run())


@pytest.mark.parametrize("name", ["mail_followup_stop", "computer_job_cancel"])
def test_review_only_call_will_not_cancel_existing_work_from_room_audio_or_a_frame(desk, name):
    from desk.tool_dispatch import ToolDispatcher
    from test_tool_dispatch import event

    _, rt, principal, _ = desk

    async def run():
        dispatcher = ToolDispatcher(rt, "unattended", principal=principal)
        dispatcher.review_only = True
        try:
            dispatcher.submit(event(name=name, arguments={}))
            _, result = await asyncio.wait_for(dispatcher.results.get(), 1)
            assert result["error"] == "TOOL_NOT_ALLOWED" and result["saved"] is False
            assert dispatcher.calls["one"].task is None
        finally:
            await dispatcher.close()

    asyncio.run(run())


def test_billable_standby_seconds_are_separate_from_elapsed_and_video_time(desk, monkeypatch):
    from types import SimpleNamespace
    from desk import live_rtc

    c, rt, principal, _ = desk
    call = RtcCall(take(rt, principal, get_ticket(c).json()["token"]))
    now = [16.0]
    monkeypatch.setattr(live_rtc, "time", SimpleNamespace(monotonic=lambda: now[0]))
    call.standby(True)
    now[0] = 45
    call.standby(True)
    now[0] = 600
    # Replayed from a silent owner call. 233 billable units cover about
    # 584 wall seconds of standby, not 233 seconds of active microphone time.
    snapshot = {"voice_seconds": 233, "voice_active_seconds": 0, "voice_paused_seconds": 233}
    assert voice_estimate(call.metered(snapshot), 600) == (16 * 55000 + 584 * 22000 + 59) // 60
    call.standby(False)
    call.video(True)
    now[0] = 606
    metered = call.metered(snapshot)
    assert metered["voice_standby_wall_seconds"] == 584
    assert metered["voice_video_seconds"] == 6
    assert voice_estimate(metered, 606) == (22 * 55000 + 590 * 22000 + 59) // 60
    assert voice_estimate({**metered, "voice_seconds": 600}, 606) == 552200
