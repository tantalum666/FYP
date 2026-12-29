"""Rescheduling changes future blocks only. A stale approval must never remove elapsed work."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from desk.app import COOKIE
from test_personal_plans import PROJECT, card, counts, decide, read, w  # noqa: F401


def advanced(world):
    saved = decide(world, card(world, PROJECT), calendar=True, reminders=True)
    progress = decide(world, saved, "step", step=1, done=True)
    first = progress["events"][0]
    world.now = datetime.fromisoformat(first["end_local"]).replace(
        tzinfo=ZoneInfo(first["timezone"])
    ).astimezone(world.now.tzinfo) + timedelta(minutes=4)
    world.rt.store.tick()
    world.c.cookies.clear()
    world.c.cookies.set(COOKIE, world.rt.store.create_owner_session())
    world.chat = None
    card(world, "我的安排")
    return progress


def test_started_blocks_remain_on_reschedule_and_undo(w):  # noqa: F811
    previous = advanced(w)
    oldest = previous["events"][0]
    p = card(w, "改到下午")
    assert p["replacing"] and len(p["events"]) == 2
    assert all(e["start_local"] > oldest["end_local"] for e in p["events"])
    assert counts(w) == (1, 3, 1)
    new = decide(w, p, calendar=True, reminders=True)
    assert new["task_id"] == previous["task_id"]
    assert new["steps"][0]["done"]
    assert len(new["events"]) == 3 and new["events"][0] == oldest
    assert len({i["id"] for i in previous["events"]} & {i["id"] for i in new["events"]}) == 1
    with w.rt.store.connection() as db:
        assert {
            row[0] for row in db.execute("SELECT event_id FROM reminders WHERE status='pending'")
        } == {i["id"] for i in new["events"][1:]}
    outcome = decide(w, new, "undo")
    assert outcome["status"] == "cancelled" and counts(w) == (1, 1, 1)
    with w.rt.store.connection() as db:
        assert w.rt.store.event(db, oldest["id"])["title"] == oldest["title"]
        assert not db.execute(
            "SELECT 1 FROM reminders WHERE status IN ('pending','due','snoozed')"
        ).fetchall()


def test_stale_partial_update_is_atomic(w):  # noqa: F811
    previous = advanced(w)
    p = card(w, "改到下午")
    # The next event was edited independently after the review.
    with w.rt.store.connection(write=True) as db:
        db.execute("UPDATE events SET version=version+1 WHERE id=?", (previous["events"][1]["id"],))
    decide(w, p, calendar=True, status=409)
    assert read(w, previous)["version"] == previous["version"] and counts(w) == (1, 3, 1)
