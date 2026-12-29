"""Plan revisions refer to the original checklist, never to an arbitrary model-supplied ID."""

import json
from datetime import datetime

from ..calendar import wall_to_utc
from ..store import DomainError
from ..tasks import OPEN, TaskAction
from .agenda import Missing, local_now
from .brief import Brief


def split_blocks(runtime, db, ids):
    """Keep active and past blocks. Only the plan's own unedited future blocks can move."""
    before, after = [], []
    now = runtime.store.clock()
    for ident in ids:
        found = db.execute(
            "SELECT data FROM events WHERE id=? AND version=1 AND deleted=0", (ident,)
        ).fetchone()
        if not found:
            raise DomainError("PLAN_EVENT_CHANGED", 409)
        event = json.loads(found["data"])
        start = wall_to_utc(datetime.fromisoformat(event["start_local"]), event["timezone"])
        (before if start <= now else after).append(ident)
    return before, after


def source(runtime, db, row):
    """Reconstruct only approved goal constraints and current owner steps."""
    if row["kind"] not in {"project", "meal", "shopping"}:
        raise Missing("Recheck this trip first.", "请先按原行程重新查价。")
    task = runtime.tasks.get(db, row["task_id"])
    if task["status"] not in OPEN or task["paused"]:
        raise Missing("This task is closed or paused.", "这条待办已结束或暂停。")
    ids = json.loads(row["events"])
    now = local_now(runtime, task["timezone"])
    try:
        kept, future = split_blocks(runtime, db, ids)
    except DomainError as error:
        raise Missing("A calendar entry was edited. I kept the schedule.",
                      "有日程已被修改，原安排保留。") from error
    if kept and (not future or row["kind"] != "project"):
        raise Missing("No future time blocks remain. The calendar is unchanged.",
                      "没有尚未开始的时段了，已保留原日程。")
    data = json.loads(row["brief"])
    if kept:
        data["sessions"] = len(future)
    if row["kind"] != "shopping":
        phases = [s["title"] for s in task["steps"]]
        if data.get("items") and data.get("phase_count"):
            phases = phases[: data.pop("phase_count")]
        data.update(title=task["title"], steps=phases, calendar=bool(ids))
        if task["due_local"]:
            due = datetime.fromisoformat(task["due_local"])
            data.update(day=due.date(), at=due.strftime("%H:%M"))
        if data.get("earliest") and data["earliest"] < str(now.date()):
            data.pop("earliest")
    source = {
        "id": row["id"],
        "version": task["version"],
        "task": task["id"],
        "events": future,
        "kept": kept,
        "original": ids,
        "done": [s["title"] for s in task["steps"] if s["done"]],
    }
    return Brief.model_validate(data), source


def merge(prior, request):
    edits = request.model_dump(exclude_none=True, exclude={"kind", "number"})
    going = prior.model_dump()
    if prior.test_checkout:
        edits.pop("test_checkout", None)
    if prior.skip_defaults:
        edits.pop("skip_defaults", None)
    if "period" in edits and "at" not in edits and prior.kind == "meal":
        going.pop("at", None)
    if "day" in edits and "earliest" not in edits:
        going.pop("earliest", None)
    return Brief.model_validate({**going, **edits})


def remove_events(runtime, db, ids):
    for ident in ids:
        if (
            db.execute(
                """UPDATE events SET deleted=1,version=version+1
                    WHERE id=? AND version=1 AND deleted=0""",
                (ident,),
            ).rowcount
            != 1
        ):
            raise DomainError("PLAN_EVENT_CHANGED", 409)
        runtime.store.record(db, "deleted", ident, {"origin": "assistant_confirmed"})


def apply(runtime, db, previous, task, use_calendar):
    row = db.execute(
        "SELECT task_id,events FROM personal_arrangements WHERE id=?", (previous["id"],)
    ).fetchone()
    if (
        not row
        or row["task_id"] != previous["task"]
        or json.loads(row["events"]) != previous["original"]
        or (previous["events"] and not use_calendar)
    ):
        raise DomainError("PLAN_EVENT_CHANGED", 409)
    original = runtime.tasks.get(db, previous["task"])
    if original["version"] != previous["version"] or original["paused"]:
        raise DomainError("VERSION_CONFLICT", 409)
    kept, future = split_blocks(runtime, db, previous["original"])
    if kept != previous["kept"] or future != previous["events"]:
        raise DomainError("PLAN_EVENT_CHANGED", 409)
    remove_events(runtime, db, previous["events"])
    update = TaskAction(action="update", task=task, expected_version=previous["version"])
    runtime.tasks.apply_action(db, previous["task"], update, origin="assistant_confirmed")
    return previous["task"]
