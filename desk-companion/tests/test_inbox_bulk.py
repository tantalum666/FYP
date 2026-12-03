from datetime import UTC, datetime
import json
from fastapi.testclient import TestClient
from desk.app import create_app
from desk.notify import Notice
from desk.store import encode
from desk.schemas import CreateEvents, EventInput


def signed(app):
    c = TestClient(app, headers={"X-Desk-Request": "1"})
    c.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    return c


def test_bulk_actions_cover_pages_keep_new_arrivals_and_leave_sources_alone(tmp_path):
    at = datetime(2026, 12, 2, 7, tzinfo=UTC)
    app = create_app(tmp_path, password="fixture", clock=lambda: at, scheduler=False)
    r = app.state.runtime
    c = signed(app)

    def make(i):
        r.notify.publish(
            Notice(f"n-{i}", "initiative", "Example", "示例", "Test", "测试", "", ""), quiet=False
        )

    for i in range(31):
        make(i)
    with r.store.connection(write=True) as db:
        db.execute(
            "INSERT INTO notice_inbox(id,source,created_at,state,content) VALUES('scoped','private/catchup',?,'open',?)",
            (at.isoformat(), encode({})),
        )
    r.store.create(CreateEvents(event=EventInput(title="Fixture appointment",start_local=datetime(2026,12,2,15,10),
                                           end_local=datetime(2026,12,2,16),reminder_minutes=[10])),"seed-event")
    with r.store.connection() as db:
        reminder = db.execute("SELECT id FROM reminders WHERE status='due'").fetchone()[0]

    def page():
        return c.get("/api/notices?open_only=true").json()

    def act(action, mark, key):
        v = c.post(
            "/api/notices/bulk",
            headers={"X-Operation-Id": key},
            json={"action": action, "through": mark},
        )
        v.raise_for_status()
        return v.json()

    before = page()
    assert before["total"] == 31 and len(before["notices"]) == 20 and before["bulk"]["badge"] == 32
    fence = before["bulk"]["through"]
    make("later")
    first = act("read", fence, "checked")
    assert first["changed"] == 32 and first["saved"] is True
    assert act("read", fence, "checked")["changed"] == 32
    listed = page()
    assert listed["total"] == 32 and listed["bulk"]["badge"] == 1
    older = c.get("/api/notices?open_only=true&before=" + listed["next"]).json()
    entries = listed["notices"] + older["notices"]
    assert [v["id"] for v in entries if not v["read"]] == ["n-later"]
    assert act("clear", fence, "cleared")["changed"] == 32
    assert [v["id"] for v in page()["notices"]] == ["n-later"]
    assert act("clear", fence, "again")["changed"] == 0
    with r.store.connection(write=True) as db:
        assert (
            db.execute("SELECT count(*) FROM notice_inbox WHERE state='open'").fetchone()[0] == 33
        )
        assert db.execute("SELECT status FROM reminders WHERE id=?", (reminder,)).fetchone()[0] == "due"
        assert not db.execute("SELECT 1 FROM inbox_items WHERE item_id='scoped'").fetchone()
        db.execute("UPDATE reminders SET status='snoozed',version=version+1 WHERE id=?", (reminder,))
    assert page()["bulk"]["total"] == 2 and page()["bulk"]["badge"] == 1
    with r.store.connection(write=True) as db:
        db.execute("UPDATE reminders SET status='due',version=version+1 WHERE id=?", (reminder,))
    assert page()["bulk"]["badge"] == 2
    reboot = create_app(tmp_path, password="fixture", clock=lambda: at, scheduler=False)
    assert signed(reboot).get("/api/notices?open_only=true").json()["bulk"] == page()["bulk"]
    assert TestClient(app).post(
        "/api/notices/bulk",
        json={"action": "clear", "through": fence},
        headers={"X-Desk-Request": "1", "X-Operation-Id": "untrusted"},
    ).status_code in (401, 403)


def test_existing_notifications_migrate_once_and_clear_does_not_dismiss_findings(tmp_path):
    r = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    n = Notice("news", "initiative", "Example", "示例", "Test", "测试", "", "")
    r.notify.publish(n, quiet=False)
    with r.store.connection(write=True) as db:
        db.execute(
            """INSERT INTO initiative_findings(id,state,created_at,data,notified,notice_id)
                      VALUES('retained','pending','2026-12-02',?,1,'news')""",
            (json.dumps({"sources": []}),),
        )
        for row in db.execute(
            "select name from sqlite_master where type='trigger' and name like 'inbox_%'"
        ).fetchall():
            db.execute("DROP TRIGGER " + row[0])
        db.execute("DROP TABLE inbox_items")
    app = create_app(tmp_path, password="fixture", scheduler=False)
    c = signed(app)
    r = app.state.runtime
    before = c.get("/api/notices?open_only=true").json()["bulk"]
    assert before["badge"] == 1
    c.post(
        "/api/notices/bulk",
        headers={"X-Operation-Id": "clear"},
        json={"action": "clear", "through": before["through"]},
    ).raise_for_status()
    assert r.notify.preview("news") is None
    with r.store.connection() as db:
        assert (
            db.execute("select state from initiative_findings where id='retained'").fetchone()[0]
            == "pending"
        )
        assert (
            db.execute("select count(*) from notice_deliveries where notice_id='news'").fetchone()[
                0
            ]
            > 0
        )
