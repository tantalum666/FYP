from datetime import UTC, datetime, timedelta
import json
from fastapi.testclient import TestClient
from desk.app import create_app
from desk.notify import Notice
from desk.tasks import TaskInput, TaskAction
from desk.workspace_data import PreferencesUpdate, WorkspacePreferences
from test_global_weather import login


def test_one_task_moves_and_closes_across_calendar_and_brief(tmp_path):
    now = datetime(2026, 12, 2, 2, tzinfo=UTC)
    app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: now)
    r = app.state.runtime
    c = login(app)
    sample = TaskInput(
        title="【示例】早餐",
        timezone="Asia/Hong_Kong",
        due_local=datetime(2026, 12, 3, 18),
        visibility="displayable",
        follow_up_enabled=False,
    )
    t = r.tasks.create(sample, "sample", origin="sample")["task"]
    r.tasks.create(TaskInput(title="Undated", follow_up_enabled=False), "undated")
    r.tasks.create(
        TaskInput(
            title="Earlier",
            timezone="Asia/Hong_Kong",
            due_local=datetime(2026, 12, 1, 12),
            follow_up_enabled=False,
        ),
        "overdue",
    )
    r.tasks.create(
        TaskInput(
            title="Private New York",
            timezone="America/New_York",
            due_local=datetime(2026, 12, 2, 22),
            follow_up_enabled=False,
        ),
        "other-zone",
    )
    start = datetime(2026, 11, 30, tzinfo=UTC) - timedelta(hours=8)
    end = start + timedelta(days=7)

    def calendar(a=start, b=end):
        return c.get("/api/calendar", params={"start": a.isoformat(), "end": b.isoformat()}).json()

    def inbox():
        return next(
            v
            for v in c.get("/api/notices?open_only=true").json()["notices"]
            if v["id"] == "morning_brief-2026-12-02"
        )

    cal = calendar()
    assert not cal["occurrences"] and not cal["reminders"] and cal["event_count"] == 0
    assert [v["title"] for v in cal["task_deadlines"]] == [
        "Earlier",
        "Private New York",
        "【示例】早餐",
    ]
    edge = datetime(2026, 12, 3, 10, tzinfo=UTC)
    assert t["id"] not in {v["task_id"] for v in calendar(start, edge)["task_deadlines"]}
    assert calendar(edge, edge + timedelta(seconds=1))["task_deadlines"][0]["task_id"] == t["id"]
    r.data.update(
        PreferencesUpdate(
            expected_version=1, preferences=WorkspacePreferences(daily_brief_enabled=True)
        ),
        "enable",
    )
    r.nudges.tick()
    r.nudges.tick()
    note = inbox()
    assert "4 项未完成待办" in note["body_zh"] and "1 项示例" in note["body_zh"]
    assert "1 项已过期" in note["current_agenda"]["body_zh"]
    original = note["body_zh"]
    update = sample.model_copy(update={"due_local": datetime(2026, 12, 2, 17)})
    t = r.tasks.action(
        t["id"], TaskAction(action="update", expected_version=t["version"], task=update), "move"
    )["task"]
    assert inbox()["current_agenda"]["next_task"] == {"id": t["id"], "title": "【示例】早餐"}
    assert "1 项待办到期" in inbox()["current_agenda"]["body_zh"]
    assert inbox()["body_zh"] == original
    r.tasks.action(t["id"], TaskAction(action="complete", expected_version=t["version"]), "finish")
    assert t["id"] not in [v["task_id"] for v in calendar()["task_deadlines"]]
    assert "3 项未完成待办" in inbox()["current_agenda"]["body_zh"]
    assert len(r.nudges.listing()["nudges"]) == 1 and not calendar()["reminders"]
    assert (
        TestClient(app)
        .get("/api/calendar", params={"start": start.isoformat(), "end": end.isoformat()})
        .status_code
        == 401
    )


def test_existing_brief_gets_live_owner_view_without_republishing(tmp_path):
    now = datetime(2026, 12, 2, 1, tzinfo=UTC)
    app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: now)
    r = app.state.runtime
    c = login(app)
    t = r.tasks.create(
        TaskInput(
            title="Breakfast",
            timezone="Asia/Hong_Kong",
            due_local=datetime(2026, 12, 3, 18),
            follow_up_enabled=False,
        ),
        "sample",
        origin="sample",
    )["task"]
    for day in ("2026-12-01", "2026-12-02"):
        r.notify.publish(
            Notice(
                "morning_brief-" + day,
                "morning_brief",
                "Morning",
                "早晨简报",
                "0 open task(s) still followed up",
                "仍在跟进的未完成事务 0 件",
                "",
                "",
            ),
            quiet=False,
        )
    with r.store.connection() as db:
        before = [tuple(row) for row in db.execute("SELECT * FROM notice_deliveries ORDER BY 1,2")]
    rows = c.get("/api/notices?open_only=true").json()["notices"]
    today = next(x for x in rows if x["id"].endswith("02"))
    prior = next(x for x in rows if x["id"].endswith("01"))
    assert today["current_agenda"]["next_task"]["id"] == t["id"] and "current_agenda" not in prior
    assert "已开启自动跟进" in prior["body_zh"]
    with r.store.connection() as db:
        assert before == [
            tuple(row) for row in db.execute("SELECT * FROM notice_deliveries ORDER BY 1,2")
        ]
        assert "current_agenda" not in json.loads(
            db.execute("SELECT content FROM notice_inbox WHERE id=?", (today["id"],)).fetchone()[0]
        )


def test_deadlines_do_not_disclose_private_tasks_to_a_display_or_hidden_owner(tmp_path):
    from desk.schemas import SettingsInput

    app = create_app(tmp_path, password="fixture", scheduler=False)
    runtime = app.state.runtime
    owner = login(app)
    params = {"start": "2026-12-02T00:00:00Z", "end": "2026-12-04T00:00:00Z"}
    for visibility in ("private", "displayable"):
        runtime.tasks.create(
            TaskInput(
                title=visibility + " marker",
                visibility=visibility,
                due_local=datetime(2026, 12, 3, 12),
            ),
            visibility,
        )

    def names(client):
        return {
            i["title"] for i in client.get("/api/calendar", params=params).json()["task_deadlines"]
        }

    assert names(owner) == {"private marker", "displayable marker"}
    owner.post(
        "/api/devices/enrol-display",
        json={"name": "Fixture display"},
        headers={"X-Desk-Request": "1", "X-Operation-Id": "enroll"},
    ).raise_for_status()
    display = TestClient(
        app, headers={"Authorization": "Bearer " + owner.cookies.get("desk_companion_device")}
    )
    assert names(display) == {"displayable marker"}
    runtime.store.update_settings(
        SettingsInput(expected_version=1, timezone="Asia/Hong_Kong", hide_private=True), "hide"
    )
    assert names(owner) == {"displayable marker"}
