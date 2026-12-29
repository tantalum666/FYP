"""Retiring a tool turn must never repeat the tool or spend another turn's receipt."""

from datetime import UTC, datetime
from threading import Event
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from desk.app import create_app
from desk import openai_sessions
from desk.openai_sessions import SessionAPI
from desk.openai_spend import DailySpend, provision, token_estimate
from desk.text_ai import TextConfig
from session_protocol_fixture import install_session_protocol


@pytest.mark.parametrize("share, sent_results", [(3_000_000, 1), (200_000, 0)])
def test_late_cost_and_delete_conflict_after_a_local_draft(
    tmp_path, monkeypatch, share, sent_results
):
    app = create_app(tmp_path / "store", password="fixture", scheduler=False)
    rt = app.state.runtime
    provider = install_session_protocol(rt)
    provider.next_calls = [("task_create_draft", {"title": "Review tomorrow's itinerary"})]
    path = tmp_path / "ledger.sqlite"
    # In the second case the original input fits but another tool result does not.
    provision(path, start="2026-12-01", through="2026-12-31", share=share)
    ledger = rt.openai_spend = DailySpend(path, lambda: datetime(2026, 12, 1, tzinfo=UTC))
    ledger.reserve("unrelated", "other", 100_000)
    usage = {"input_tokens": 120, "output_tokens": 18}
    reads, deletes, delays = [], [], []
    started, release = Event(), Event()
    clock = SimpleNamespace(monotonic=lambda: time.monotonic() + sum(delays), sleep=delays.append)
    monkeypatch.setattr(openai_sessions, "time", clock)

    def handle(request):
        suffix = request.url.path.removeprefix(provider.root)
        if request.method == "GET" and suffix == "/sess_sample1/turns/turn_1":
            started.set()
            assert release.wait(5)
            reads.append(sum(delays))
            return httpx.Response(
                200,
                json={
                    "session_id": "sess_sample1",
                    "id": "turn_1",
                    "status": ("in_progress" if sent_results else "waiting")
                    if reads[-1] < 5.3
                    else "cancelled",
                    "usage": usage if reads[-1] >= 7.57 else None,
                },
            )
        if request.method == "DELETE":
            deletes.append(suffix)
            if len(deletes) == 1:
                return httpx.Response(409, json={"error": {"code": "still_active"}})
        result = provider(request)
        if (
            suffix == "/sess_sample1"
            and request.method == "GET"
            and result.is_success
            and provider.functions
            and not deletes
        ):
            return httpx.Response(200, json={"id": "sess_sample1", "status": "in_progress"})
        return result

    rt.text_ai.transport = httpx.MockTransport(handle)
    c = TestClient(app, headers={"X-Desk-Request": "1"})
    c.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()

    def send():
        return (
            c.post(
                "/api/assistant/messages",
                headers={"X-Operation-Id": "late-meter"},
                json={"message": "Help me plan the next step."},
            )
            .raise_for_status()
            .json()
        )

    rt.text_ai.sessions.start_cleanup()
    try:
        result = send()
        assert result["kind"] == "draft" and not result["saved"]
        assert started.wait(3) and not deletes
        assert send()["proposal"]["id"] == result["proposal"]["id"]
        release.set()
        rt.text_ai.sessions.pending_cleanup.result(timeout=5)
    finally:
        release.set()
        rt.text_ai.sessions.shutdown()
    assert len(rt.assistant.proposals()) == 1 and not rt.tasks.listing()["tasks"]
    assert len(provider.creations) == 1 and len(provider.functions) == sent_results
    assert sum(e["type"].endswith(".cancel") for e in provider.events) == 1
    assert ledger.summary()["accounted_usd"] == (100_000 + token_estimate(usage)) / 1_000_000
    assert reads[-1] >= 7.57 and deletes == ["/sess_sample1"] * 2 and not provider.sessions
    assert provider.requests[-1] == ("GET", "/sess_sample1")
    assert not rt.text_ai.sessions.sessions.has_resources(rt.text_ai.sessions.destination())


@pytest.mark.parametrize(
    "mismatch",
    [
        {"id": "turn_old"},
        {"session_id": "sess_other"},
        {"subagent_id": "child"},
    ],
)
def test_unrelated_usage_is_never_reconciled(mismatch):
    def handle(request):
        assert request.method == "GET" and request.url.path.endswith("/sess_a/turns/turn_1")
        return httpx.Response(
            200,
            json={
                "id": "turn_1",
                "session_id": "sess_a",
                "status": "completed",
                "usage": {"input_tokens": 10, "output_tokens": 4},
                **mismatch,
            },
        )

    api = SessionAPI(TextConfig(), httpx.MockTransport(handle), deadline=time.monotonic() + 10)
    try:
        assert api.terminal_usage("sess_a", "turn_1", background=True) is None
    finally:
        api.client.close()


@pytest.mark.parametrize(
    "remaining",
    [
        {"id": "sess_a", "status": "in_progress"},
        {"id": "sess_other", "status": "idle"},
    ],
)
def test_conflict_requires_the_original_idle_session_or_defers_to_cleanup(remaining):
    calls = []

    def handle(request):
        calls.append(request.method)
        if request.method == "DELETE":
            return httpx.Response(409)
        assert request.method == "GET"
        return httpx.Response(
            200, json=({"id": "sess_a", "status": "idle"} if len(calls) == 1 else remaining)
        )

    api = SessionAPI(TextConfig(), httpx.MockTransport(handle), deadline=time.monotonic() + 10)
    try:
        assert not api.close_remote("sess_a")
        assert calls == ["GET", "DELETE", "GET"]
    finally:
        api.client.close()


def test_missing_usage_leaves_room_for_deletion_without_polling_the_visible_reply(monkeypatch):
    now, requests = [time.monotonic()], []
    clock = SimpleNamespace(
        monotonic=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s)
    )
    monkeypatch.setattr(openai_sessions, "time", clock)

    def pending(request):
        assert request.method == "GET" and request.url.path.endswith("/sess_a/turns/turn_1")
        requests.append(now[0])
        return httpx.Response(
            200,
            json={
                "id": "turn_1",
                "session_id": "sess_a",
                "status": "cancelled",
                "usage": None,
            },
        )

    api = SessionAPI(TextConfig(), httpx.MockTransport(pending), deadline=now[0] + 18)
    try:
        assert api.terminal_usage("sess_a", "turn_1") is None
        assert len(requests) == 1
        assert api.terminal_usage("sess_a", "turn_1", background=True) is None
        assert 2 <= len(requests[1:]) <= 7
        assert requests[-1] > requests[0] and now[0] < api.deadline - 1
        before = len(requests)
        api.deadline = now[0] + 1
        assert api.terminal_usage("sess_a", "turn_1", background=True) is None
        assert len(requests) == before
    finally:
        api.client.close()
