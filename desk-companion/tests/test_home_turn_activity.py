"""The ordinary app paths, including legacy data, retries, and refused voice startup."""

import asyncio
from datetime import UTC, datetime

from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from desk.app import COOKIE
from desk.connectors.public_capture_transport import CaptureResponse, PublicCaptureClient
from desk.openai_live import OPENAI_LIVE_ENDPOINT
from desk.openai_spend import DailySpend, provision
from desk.voice import VoiceConfig
from test_home_continuity import normal_desk, preferences
from voice_fixtures import Socket


def post(client, text, key, **extra):
    r = client.post(
        "/api/assistant/messages",
        json={
            "message": text,
            "language": "zh",
            "continue_home": True,
            **extra,
        },
        headers={"X-Operation-Id": key},
    )
    r.raise_for_status()
    return r.json()


def test_read_and_browse_in_one_thread_with_separate_work_and_retry(tmp_path, monkeypatch):
    runtime, provider, client = normal_desk(tmp_path)
    runtime.jobs.computer_use.enabled = True
    preferences(client).raise_for_status()
    calls = []

    def fetch(self, url, checkpoint, *, allow_chunked):
        assert allow_chunked
        checkpoint()
        calls.append(url)
        return CaptureResponse(
            b"<html><body><p>A sample on the bookshelf.</p></body></html>", "text/html"
        )

    monkeypatch.setattr(PublicCaptureClient, "fetch", fetch)
    first = post(client, "读取公开网页 https://example.com/", "read")
    assert "A sample on the bookshelf." in first["message"]
    assert [s["tool"] for s in first["turn_work"]["steps"]] == ["read_public_page"]
    second = post(client, "请打开 https://example.com/ 然后点击目录", "browse")
    assert second["conversation_id"] == first["conversation_id"]
    assert second["proposal"]["kind"] == "browser_research"
    assert second["proposal"]["data"]["browser"]["goal"].endswith("点击目录")
    assert [s["tool"] for s in second["turn_work"]["steps"]] == ["browser_research_draft"]
    assert second["turn_work"]["steps"][0]["risk"] == "draft"
    assert not runtime.jobs.listing() and len(calls) == 1 and not provider.creations
    again = post(client, "读取公开网页 https://example.com/", "read")
    assert (
        again["turn_work"] == first["turn_work"]
        and again["history_ids"] == first["history_ids"]
        and len(calls) == 1
    )
    restored = client.get("/api/assistant/continuity").json()["turns"]
    assert len(restored) == 4 and restored[1]["turn_work"] == first["turn_work"]
    assert restored[3]["browserProposal"] == second["proposal"]["id"]
    assert not runtime.home_history.provider_turns(
        {"kind": "owner", "session": client.cookies[COOKIE]}, "text"
    )


def test_home_reaches_previous_pages_after_two_hundred_messages(tmp_path):
    r, _, c = normal_desk(tmp_path)
    preferences(c).raise_for_status()
    who = {"kind": "owner", "session": c.cookies[COOKIE]}
    stamp = r.home_history.stamp(who)
    chat = r.voice.conversations.open(who, "revision")
    for i in range(108):
        r.home_history.write_pair(
            stamp, who, chat, str(i), "Question " + str(i), "Reply " + str(i), "en"
        )
    page = c.get("/api/assistant/continuity").json()
    turns = page["turns"]
    while page.get("older_cursor"):
        page = c.get("/api/assistant/continuity", params={"before": page["older_cursor"]}).json()
        turns = page["turns"] + turns
    assert len(turns) == len({t["id"] for t in turns}) == 216
    assert turns[0]["body"] == "Question 0" and turns[-1]["body"] == "Reply 107"
    assert len(r.conversations.listing()) == 1


def test_denied_voice_upgrade_releases_only_its_reservation(tmp_path):
    r, _, c = normal_desk(tmp_path / "desk")
    who = {"kind": "owner", "session": c.cookies[COOKIE]}
    path = tmp_path / "spend.sqlite"
    provision(path, start="2026-12-01", through="2026-12-31", share=3_000_000)
    spend = r.openai_spend = DailySpend(path, lambda: datetime(2026, 12, 1, 3, tzinfo=UTC))
    spend.reserve("unrelated", "other", 200_000)
    r.voice.config = VoiceConfig(
        "openai_live",
        OPENAI_LIVE_ENDPOINT,
        "gpt-live-1.1",
        "fixture-only",
        "marin",
        backend_model="gpt-6.2-sol",
    )

    class Refused:
        async def __aenter__(self):
            raise InvalidStatus(
                Response(
                    403,
                    "Forbidden",
                    Headers(),
                    b'{"error":{"code":"unsupported_country_region_territory"}}',
                )
            )

        async def __aexit__(self, *args):
            pass

    r.voice.connector = lambda *a, **k: Refused()
    for _ in range(2):
        sock = Socket()
        asyncio.run(r.voice.run(sock, r.voice.consume(r.voice.ticket(who)["ticket"]), "zh"))
        assert any(e.get("code") == "OPENAI_REGION_UNSUPPORTED" for e in sock.messages)
    assert spend.summary()["accounted_usd"] == 0.2

    class AcceptedWithoutReceipt:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def send(self, data):
            raise RuntimeError("State unknown after upgrade")

    r.voice.connector = lambda *a, **k: AcceptedWithoutReceipt()
    asyncio.run(r.voice.run(Socket(), r.voice.consume(r.voice.ticket(who)["ticket"]), "zh"))
    assert spend.summary()["accounted_usd"] == 2.7
