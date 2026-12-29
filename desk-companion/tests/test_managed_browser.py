"""Agents wire/authority regressions; every request uses an offline transport."""

import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from desk.app import create_app
from desk.computer_use_models import ComputerUseInput, validate_computer_request
from desk.jobs import JobApproval, JobService
from desk.managed_browser_client import ManagedBrowserClient
from desk.store import DomainError, encode
from desk.text_ai import TextConfig


class Events(httpx.AsyncByteStream):
    def __init__(self, provider):
        self.provider = provider

    async def __aiter__(self):
        p = self.provider
        while not p.input:
            await asyncio.sleep(0.001)
        yield self.line(
            "agent.session.turn.item.added", item={"type": "computer_use_call", "id": "browser-1"}
        )
        if p.drop_stream and p.stream_count == 1:
            return
        while not p.approved or p.never_complete or (p.auth_form and not p.auth_resolved):
            await asyncio.sleep(0.001)
        yield self.line(
            "agent.session.turn.item.done", item={"type": "computer_use_call", "id": "browser-1"}
        )
        p.completed = True
        if p.miss_terminal_event:
            return
        yield self.line("agent.session.turn.completed", turn={"id": "turn-1"})

    @staticmethod
    def line(kind, **data):
        return ("data: " + json.dumps({"type": kind, **data}) + "\n\n").encode()


class Provider:
    def __init__(self):
        self.calls, self.decisions = [], []
        self.input = self.approved = self.deleted = False
        self.session_origin = "https://books.toscrape.com"
        self.origin = self.session_origin
        self.report = "The first book costs GBP51.77. https://books.toscrape.com/"
        self.authentication = self.never_complete = self.delete_fails = self.create_uncertain = (
            False
        )
        self.on_read = None
        self.completed = self.empty_ack = self.drop_stream = self.auth_accepted = False
        self.auth_form = None
        self.auth_resolved = False
        self.resolved_requests = set()
        self.stream_count = 0
        self.miss_terminal_event = False

    async def __call__(self, request):
        path = request.url.path
        body = json.loads(request.content) if request.content else {}
        self.calls.append((request.method, path, body))
        assert request.url.host == "api.openai.com"
        if request.method == "POST" and path.endswith("/sessions"):
            assert request.headers["Idempotency-Key"].endswith("/create")
            assert body["environment"]["network"] == {
                "access": "restricted",
                "allowed_domains": [self.session_origin.removeprefix("https://")],
            }
            assert body["agent"]["multi_agent"] == {"enabled": False}
            assert body["agent"]["tools"] == [{"type": "computer_use"}]
            if self.create_uncertain:
                raise httpx.ReadTimeout("No creation response", request=request)
            return httpx.Response(
                201, json={"id": "sess_fixture", "environment": {"id": "env_fixture"}}
            )
        if request.method == "GET" and "/environments/" in path:
            return httpx.Response(200, json={"id": "env_fixture", "status": "connected"})
        if request.method == "GET" and path.endswith("/events"):
            self.stream_count += 1
            return httpx.Response(200, stream=Events(self))
        if request.method == "POST" and path.endswith("/events"):
            event = body["events"][0]
            if event["type"] == "agent.session.input.message":
                self.input = True
            elif event["type"].endswith("approval_request_result"):
                self.decisions.append(event["response"])
                self.resolved_requests.add(event["request_id"])
                if event["response"]["type"] == "browser_authentication":
                    self.auth_resolved = True
                    self.auth_accepted = event["response"].get("action") == "submit"
                else:
                    self.approved = event["response"].get("decision") == "approve"
            return (
                httpx.Response(202)
                if self.empty_ack
                else httpx.Response(202, json={"accepted": True})
            )
        if request.method == "DELETE":
            self.deleted = not self.delete_fails
            return httpx.Response(200, json={"deleted": self.deleted})
        if path.endswith("/items"):
            return httpx.Response(
                200,
                json={
                    "has_more": False,
                    "data": [
                        {"type": "computer_use_call", "id": "browser-1", "turn_id": "turn-1"},
                        {
                            "id": "message-1",
                            "turn_id": "turn-1",
                            "type": "message",
                            "role": "assistant",
                            "phase": "commentary",
                            "status": "completed",
                            "content": [{"type": "output_text", "text": "I will look."}],
                        },
                        {
                            "id": "message-2",
                            "turn_id": "turn-1",
                            "type": "message",
                            "role": "assistant",
                            "phase": "final_answer",
                            "status": "completed",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": self.report,
                                }
                            ],
                        },
                    ],
                },
            )
        if self.deleted:
            return httpx.Response(404, json={"error": {"code": "not_found"}})
        if path.endswith("/turns"):
            return httpx.Response(
                200,
                json={
                    "has_more": False,
                    "data": [
                        {
                            "id": "turn-1",
                            "subagent_id": None,
                            "status": "completed" if self.completed else "in_progress",
                            "usage": None,
                        }
                    ]
                    if self.input
                    else [],
                },
            )
        if self.on_read:
            callback, self.on_read = self.on_read, None
            callback()
        required = (
            []
            if self.approved
            else [
                {
                    "type": "computer_use_approval_request",
                    "request_id": "approval-1",
                    "turn_id": "turn-1",
                    "request": {"type": "browser_authentication"}
                    if self.authentication
                    else {"type": "browser_origin_access", "origin": self.origin},
                }
            ]
        )
        if self.approved and self.auth_form and not self.auth_accepted:
            required = [
                {
                    "type": "computer_use_approval_request",
                    "request_id": "auth-1",
                    "turn_id": "turn-1",
                    "request": self.auth_form,
                }
            ]
        return httpx.Response(
            200,
            json={
                "status": "idle",
                "usage": None,
                "required_actions": [
                    a for a in required if a["request_id"] not in self.resolved_requests
                ],
            },
        )


class FastClient(ManagedBrowserClient):
    # Active budget must clear origin approval before auth_wait credits start.
    # 0.25s raced suite scheduling (~375ms JOB_DEADLINE_EXCEEDED before owner_input).
    # Keep this far below production 90s; auth abandonment still uses auth_seconds.
    active_seconds = 2.0
    auth_seconds = 1
    poll_seconds = 0.001
    snapshot_seconds = 0.005


@pytest.fixture
def world(tmp_path):
    app = create_app(tmp_path, password="fixture", scheduler=False)
    r = app.state.runtime
    r.text_ai.config = TextConfig(
        "openai", "gpt-6.1-sol", "https://api.openai.com/v1/responses", "synthetic-key"
    )
    provider = Provider()
    r.text_ai.transport = httpx.MockTransport(provider)
    r.jobs.managed_browser.enabled = True
    r.jobs.managed_browser.client_factory = FastClient
    client = TestClient(app)
    assert (
        client.post(
            "/api/session",
            json={"username": "owner", "password": "fixture"},
            headers={"X-Desk-Request": "1"},
        ).status_code
        == 200
    )
    owner = {"kind": "owner", "session": client.cookies.get("desk_companion_session")}
    return r, provider, client, owner


def prepare(world, key="prepare"):
    r, _, _, owner = world
    return r.jobs.prepare(
        ComputerUseInput(
            engine="managed",
            title="Compare public books",
            goal="Compare two public book prices",
            start_url="https://books.toscrape.com/",
            public_only=True,
            share_screen=True,
        ),
        key,
        principal=owner,
    )["job"]


def approve(r, job):
    detail = r.jobs.detail(job["id"], review=True)
    r.jobs.approve(
        job["id"],
        JobApproval(expected_version=detail["version"], intent_hash=detail["intent_hash"]),
        job["id"] + "/approve",
    )


def result(world, job):
    return world[0].jobs.detail(job["id"], review=True)


def test_approved_job_gets_one_final_report_and_confirmed_deletion(world):
    r, provider, client, _ = world
    job = prepare(world)
    r.jobs.run_one()
    assert provider.calls == []
    approve(r, job)
    r.jobs.run_one()
    done = result(world, job)
    assert done["state"] == "succeeded"
    assert done["result"]["quality"] == "not_goal_completion"
    assert "query_failure" not in done["result"]
    report = done["result"]["readback"]
    assert report["report"].startswith("The first book") and "I will look" not in report["report"]
    assert report["activity_count"] == 1 and report["cost_receipt"] == "unknown"
    assert report["session_deletion_confirmed"] and report["resumable"] is False
    assert not r.jobs.managed_browser.blocker.exists()
    assert client.get(f"/api/computer/computer-use/jobs/{job['id']}/screen").status_code == 404
    count = len(provider.calls)
    assert prepare(world)["id"] == job["id"]
    r.jobs.run_one()
    assert len(provider.calls) == count  # No replay on retry or polling.
    bundle = JobService.validate_backup(r.jobs.export())
    assert bundle["jobs"][0]["request"]["executor"] == "managed_public_browser_v1"
    raw = r.jobs.managed_browser.root / job["id"] / "managed-result.json"
    raw.write_text(raw.read_text().replace("GBP51.77", "GBP0.00"))
    assert r.jobs.managed_browser.verify(done["request"])["verified"] is False


def test_readable_report_of_site_denial_is_marked_as_failed_lookup(world):
    r, provider, _, _ = world
    provider.report = (
        "The hotel's site returned “Access Denied” before I could search. "
        "Availability remains unknown. I couldn't verify room types or prices."
    )
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    detail = result(world, job)
    assert detail["state"] == "succeeded"
    assert detail["result"]["verified"] is True
    assert detail["result"]["query_failure"] == "access_denied"
    assert detail["result"]["readback"]["report"] == provider.report
    summary = r.jobs.detail(job["id"])
    assert summary["result"]["query_failure"] == "access_denied"
    assert "readback" not in summary["result"]


def test_expired_owner_never_creates_a_managed_session(world):
    r, provider, _, _ = world
    job = prepare(world)
    approve(r, job)
    with r.store.connection(write=True) as conn:
        conn.execute("UPDATE sessions SET expires='2000-01-01'")
    r.jobs.run_one()
    assert result(world, job)["error"] == "RUN_SESSION_EXPIRED"
    assert provider.calls == []


@pytest.mark.parametrize("kind", ["origin", "authentication"])
def test_unadmitted_origin_and_auth_are_never_auto_approved(world, kind):
    r, provider, _, _ = world
    provider.origin = "https://not-admitted.example"
    provider.authentication = kind == "authentication"
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    assert result(world, job)["state"] == "failed"
    assert result(world, job)["error"] == "COMPUTER_MANAGED_OWNER_REQUIRED"
    assert provider.deleted
    assert provider.decisions == (
        [{"type": "browser_authentication", "action": "cancel"}]
        if kind == "authentication"
        else [{"type": "browser_origin_access", "decision": "deny"}]
    )


def test_cancel_during_running_sends_cancel_and_deletes_without_publishing(world):
    r, provider, _, _ = world
    job = prepare(world)
    approve(r, job)
    provider.on_read = lambda: r.jobs.cancel(job["id"], "owner-stop")
    r.jobs.run_one()
    assert result(world, job)["state"] == "cancelled"
    assert result(world, job)["result"] is None
    assert provider.deleted
    assert any(
        c[2].get("events", [{}])[0].get("type") == "agent.session.input.cancel"
        for c in provider.calls
    )
    assert not r.jobs.managed_browser.blocker.exists()


def test_idle_snapshot_without_terminal_event_is_not_success(world):
    r, provider, _, _ = world
    provider.never_complete = True
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    assert result(world, job)["state"] == "failed"
    assert result(world, job)["error"] == "JOB_DEADLINE_EXCEEDED"
    assert provider.deleted


@pytest.mark.parametrize("failure", ["delete_fails", "create_uncertain"])
def test_uncertain_remote_resources_block_new_work_and_never_repeat_creation(world, failure):
    r, provider, _, _ = world
    setattr(provider, failure, True)
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    assert result(world, job)["state"] == "unknown"
    assert r.jobs.managed_browser.blocker.exists()
    with pytest.raises(DomainError, match="COMPUTER_CLEANUP_REQUIRED"):
        prepare(world, "again")
    r.jobs.run_one()
    assert len([c for c in provider.calls if c[0] == "POST" and c[1].endswith("/sessions")]) == 1


def test_managed_requires_explicit_engine_and_does_not_relabel_legacy_intents(world):
    job = prepare(world)
    request = result(world, job)["request"]
    original = {**request, "executor": "public_browser_computer_v1"}
    original.pop("engine")
    before = encode(original)
    assert encode(validate_computer_request(original)) == before
    with pytest.raises(ValueError, match="environment"):
        validate_computer_request({**request, "engine": "local"})
    with pytest.raises(ValidationError):
        ComputerUseInput(
            engine="managed",
            title="No local fixture",
            goal="Read",
            start_url="demo:flights",
            public_only=True,
            share_screen=True,
        )
    with pytest.raises(ValidationError):
        ComputerUseInput(
            engine="managed",
            title="No resumed login",
            goal="Read",
            start_url="https://books.toscrape.com/",
            public_only=True,
            share_screen=True,
            source_job_id=job["id"],
        )


def test_operator_opt_out_never_silently_uses_local_browser(world):
    r, provider, _, _ = world
    r.jobs.managed_browser.enabled = False
    with pytest.raises(DomainError, match="COMPUTER_USE_UNAVAILABLE"):
        prepare(world)
    assert not provider.calls


def test_cleanup_retries_conflict_after_cancellation_without_replaying_work(world):
    r, provider, _, _ = world
    calls = []

    async def delayed(request):
        if request.method == "DELETE":
            calls.append(1)
            if len(calls) == 1:
                return httpx.Response(409, json={"error": {"code": "session_busy"}})
        return await provider(request)

    r.text_ai.transport = httpx.MockTransport(delayed)
    provider.never_complete = True
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    assert result(world, job)["state"] == "failed" and provider.deleted
    assert len(calls) == 2 and not r.jobs.managed_browser.blocker.exists()
    assert sum(c[0] == "POST" and c[1].endswith("/sessions") for c in provider.calls) == 1
    assert (
        sum(
            c[2].get("events", [{}])[0].get("type") == "agent.session.input.message"
            for c in provider.calls
        )
        == 1
    )


def test_input_is_sent_once_before_waiting_for_lazy_environment_connection(world):
    r, provider, _, _ = world
    statuses = ["pending", "pending", "ready"]
    reads = []

    async def provisioning(request):
        if "/environments/" in request.url.path:
            reads.append(1)
            assert provider.input
            return httpx.Response(200, json={"id": "env_fixture", "status": statuses.pop(0)})
        return await provider(request)

    r.text_ai.transport = httpx.MockTransport(provisioning)
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    assert result(world, job)["state"] == "succeeded" and len(reads) == 3


def test_lost_origin_ack_reconciles_same_request_without_replaying_input(world):
    r, provider, _, _ = world
    attempts = []

    async def transport(request):
        if request.method == "POST" and request.url.path.endswith("/events"):
            body = json.loads(request.content)
            event = body["events"][0]
            if event.get("response", {}).get("decision") == "approve":
                attempts.append((request.headers["idempotency-key"], body))
                if len(attempts) == 1:
                    raise httpx.ReadTimeout("Lost before origin acceptance", request=request)
        return await provider(request)

    r.text_ai.transport = httpx.MockTransport(transport)
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    assert result(world, job)["state"] == "succeeded"
    assert len(attempts) == 2 and attempts[0] == attempts[1]


def test_cleanup_cancels_pending_origin_before_deletion(world):
    r, provider, _, _ = world
    cancelled = []

    async def transport(request):
        if request.method == "DELETE" and not cancelled:
            return httpx.Response(409, json={"error": {"code": "approval_pending"}})
        if request.method == "POST" and request.url.path.endswith("/events"):
            event = json.loads(request.content)["events"][0]
            if event.get("response", {}).get("decision") == "cancel":
                cancelled.append(event["request_id"])
        return await provider(request)

    r.text_ai.transport = httpx.MockTransport(transport)
    # Leave the registered origin waiting when the owner cancels the job.
    job = prepare(world)
    approve(r, job)
    provider.on_read = lambda: r.jobs.cancel(job["id"], "cancel-while-origin-pending")
    r.jobs.run_one()
    assert cancelled and provider.deleted
    assert result(world, job)["state"] == "cancelled"


def test_refused_hosted_create_never_blocks_the_next_task_or_holds_its_budget(world, tmp_path):
    from datetime import UTC, datetime
    from desk.openai_spend import DailySpend, provision

    r, provider, _, _ = world
    path = tmp_path / "admission.sqlite3"
    provision(path, start="2026-12-01", through="2026-12-31", share=4_000_000)
    r.openai_spend = DailySpend(path, lambda: datetime(2026, 12, 1, 3, tzinfo=UTC))
    r.openai_spend.reserve("existing", "other", 300_000)

    async def deny(request):
        assert request.method == "POST" and request.url.path.endswith("/agents/sessions")
        return httpx.Response(403, json={"error": {"code": "unsupported_country_region_territory"}})

    r.text_ai.transport = httpx.MockTransport(deny)
    job = prepare(world)
    approve(r, job)
    r.jobs.run_one()
    refused = result(world, job)
    assert refused["state"] == "failed" and refused["error"] == "OPENAI_REGION_UNSUPPORTED"
    assert not r.jobs.managed_browser.blocker.exists()
    assert r.openai_spend.summary()["accounted_usd"] == 0.3
