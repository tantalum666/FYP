"""Read/write boundaries of the normal UI for the same isolated account."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from desk.app import create_app
from desk.schemas import CreateEvents, EventInput
from desk.tasks import TaskInput
from test_integration_boundaries import owner_at, paired_at

NOW = datetime(2026, 12, 29, 1, 30, tzinfo=UTC)
RANGE = dict(start=NOW.isoformat(), end=(NOW + timedelta(days=1)).isoformat())


@pytest.fixture
def screens(tmp_path):
    app = create_app(tmp_path, clock=lambda: NOW, password="fixture", scheduler=False)
    r = app.state.runtime
    owner = owner_at(app)
    display = paired_at(app, owner)
    r.tasks.create(TaskInput(title="Private checklist", next_step="Private action"), "task")
    for name, hour, visibility in [
        ("Private appointment", 10, "private"),
        ("Displayable class", 12, "displayable"),
    ]:
        r.store.create(
            CreateEvents(
                event=EventInput(
                    title=name,
                    start_local=datetime(2026, 12, 29, hour),
                    end_local=datetime(2026, 12, 29, hour + 1),
                    visibility=visibility,
                )
            ),
            "cal-" + visibility,
        )
    return owner, display


@pytest.mark.parametrize(
    "route", ["workspace", "calendar", "event", "chat-day", "chat-tasks", "phone"]
)
def test_an_approved_screen_only_shows_displayable_content(screens, route):
    owner, d = screens
    with owner.app.state.runtime.store.connection() as db:
        rows = db.execute(
            "SELECT id FROM events WHERE json_extract(data,'$.visibility')='private'"
        ).fetchall()
    if route == "event":
        url = f"/api/events/{rows[0]['id']}"
        assert "Private appointment" in owner.get(url).text
        result = d.get(url)
    elif route.startswith("chat-"):
        result = d.post(
            "/api/assistant/messages",
            json={"message": "今天的日程" if route == "chat-day" else "我的待办", "language": "zh"},
            headers={"X-Operation-Id": uuid4().hex},
        )
    else:
        path = "/api/phone/snapshot" if route == "phone" else "/api/" + route
        result = d.get(path, params=RANGE if route == "calendar" else {})
        if route == "calendar":
            assert "Displayable class" in result.text
    assert result.status_code in (200, 403, 404)
    assert not any(
        word in result.text
        for word in ("Private appointment", "Private checklist", "Private action")
    )


def test_display_cannot_change_a_private_calendar_or_turn_off_privacy(screens):
    owner, display = screens
    store = owner.app.state.store
    old = store.revision()
    when = dict(
        title="Private new appointment",
        start_local="2026-12-29T16:30:00",
        end_local="2026-12-29T17:00:00",
        visibility="private",
    )

    def write(url, body):
        return display.post(url, headers={"X-Operation-Id": uuid4().hex}, json=body)

    assert write("/api/events", dict(event=when)).status_code == 403
    assert (
        write(
            "/api/settings", dict(expected_version=1, timezone="Asia/Hong_Kong", hide_private=False)
        ).status_code
        == 403
    )
    assert store.revision() == old


@pytest.mark.parametrize("channel", ["text", "voice"])
def test_screen_tool_returns_public_titles_and_anonymous_private_blocks(screens, channel):
    from desk.tool_policy import execute_tool

    runtime = screens[0].app.state.runtime
    result = execute_tool(
        runtime, "calendar_query", RANGE, "day", scope="paired-qa", channel=channel,
        allow_memory=False, principal={"kind": "display"},
    )
    titles = {item["title"] for item in result["occurrences"]}
    assert "Displayable class" in titles and "Private appointment" not in titles
    assert any(item.get("redacted") and not item["title"] for item in result["occurrences"])
    task = runtime.tasks.listing()["tasks"][0]
    denied = execute_tool(
        runtime, "task_details", {"task_id": task["id"]}, "progress", scope="paired-qa",
        channel=channel, allow_memory=False, principal={"kind": "display"},
    )
    assert denied["error"] == "OWNER_SIGN_IN_REQUIRED" and "Private" not in str(denied)


def test_login_marker_survives_restart_but_is_not_a_grant(tmp_path, monkeypatch):
    from test_shared_desk import configure, login, ROOT, HEADERS
    from fastapi.testclient import TestClient

    configure(monkeypatch)
    app = create_app(tmp_path, scheduler=False, password="fixture")
    first = login(app)
    other = login(app)
    tag = first.get("/api/session-mode").json()["login_tag"]
    assert tag == first.get("/api/session").json()["login_tag"]
    assert tag != other.get("/api/session-mode").json()["login_tag"]
    old = {"X-Desk-Login": tag}
    guest = TestClient(app, base_url=ROOT, headers=HEADERS)
    assert guest.get("/api/workspace", headers=old).status_code == 401
    assert other.get("/api/workspace", headers=old).status_code == 401
    assert other.delete("/api/session", headers=old).status_code == 401
    assert other.get("/api/workspace").is_success
    restored = TestClient(
        create_app(tmp_path, scheduler=False, password="fixture"), base_url=ROOT, headers=HEADERS
    )
    restored.cookies.update(first.cookies)
    assert restored.get("/api/session-mode").json()["login_tag"] == tag
    assert restored.get("/api/workspace", headers=old).status_code == 200
    first.delete("/api/session", headers=old).raise_for_status()
    assert restored.get("/api/workspace", headers=old).status_code == 401


@pytest.mark.parametrize("shared", [False, True])
def test_a_paired_controller_is_not_the_owner_of_a_new_private_chat_draft(tmp_path, monkeypatch, shared):
    from fastapi.testclient import TestClient
    from test_access_outputs import pair
    from test_shared_desk import configure, login, ROOT

    if shared:
        configure(monkeypatch)
    app = create_app(tmp_path, clock=lambda: NOW, password="fixture", scheduler=False)
    owner = login(app) if shared else owner_at(app)
    device, _ = pair(app.state.runtime.access)
    controller = TestClient(
        app, base_url=ROOT if shared else "http://testserver",
        headers={"X-Desk-Request": "1", "Authorization": "Bearer " + device["token"]},
    )
    r = owner.post(
        "/api/assistant/messages",
        json={"message": "Track: Owner travel journal", "language": "en"},
        headers={"X-Desk-Request": "1", "X-Operation-Id": "daily-owner-task"},
    )
    proposal = r.raise_for_status().json()["proposal"]
    assert proposal["data"]["task"]["visibility"] == "private"
    listing = controller.get("/api/assistant/proposals")
    decision = "/api/assistant/proposals/" + proposal["id"] + "/decisions"
    refused = controller.post(decision, json={"action": "confirm"},
                              headers={"X-Operation-Id": "controller-approval"})
    assert ("Owner travel journal" in listing.text, refused.status_code) == (False, 403)
    assert not app.state.runtime.tasks.export()["tasks"]
    accepted = owner.post(decision, json={"action": "confirm"},
                          headers={"X-Operation-Id": "owner-approval", "X-Desk-Request": "1"})
    assert accepted.raise_for_status().json()["saved"]
    assert controller.post(decision, json={"action": "confirm"},
                           headers={"X-Operation-Id": "owner-approval"}).status_code == 403


def test_interactive_voice_review_remains_owner_only_after_reopening(screens):
    import asyncio
    from fastapi.testclient import TestClient
    from desk.app import COOKIE
    from desk.tool_dispatch import ToolDispatcher
    from test_access_outputs import pair

    owner, _ = screens
    runtime = owner.app.state.runtime
    person = {"kind": "owner", "id": "owner", "session": owner.cookies[COOKIE]}

    async def ask():
        dispatch = ToolDispatcher(runtime, "private-task", principal=person)
        try:
            dispatch.submit({"id": "private", "name": "task_create_draft",
                             "arguments": {"title": "Spoken travel note"}})
            _, result = await asyncio.wait_for(dispatch.results.get(), 5)
            dispatch.delivered("private", result)
            return result["proposal"]["id"]
        finally:
            await dispatch.close()

    ident = asyncio.run(ask())
    # A related voice action must not change the audience of an unrelated
    # controller draft subsequently produced by the legacy desk.
    prior = runtime.assistant.tool("task_create_draft", {"title": "Legacy review"}, "legacy-only")
    controller, _ = pair(runtime.access)
    reopened = create_app(runtime.store.directory, clock=lambda: NOW, password="fixture", scheduler=False)
    paired = TestClient(
        reopened, headers={"X-Desk-Request": "1", "Authorization": "Bearer " + controller["token"]},
    )
    assert ident in owner.get("/api/assistant/proposals").text
    proposals = paired.get("/api/assistant/proposals").json()["proposals"]
    assert [p["id"] for p in proposals] == [prior["proposal"]["id"]]
    assert paired.post(f"/api/assistant/proposals/{ident}/decisions",
                       json={"action": "cancel"}, headers={"X-Operation-Id": "paired"}).status_code == 403
    assert ident in owner.get("/api/assistant/proposals").text
