"""Plan revisions refer to the original checklist, never to an arbitrary model-supplied ID."""

import json
from datetime import datetime

from ..store import DomainError
from ..tasks import OPEN, TaskAction
from .agenda import Missing, local_now
from .brief import Brief


def source(runtime, db, row):
    """Reconstruct only approved goal constraints and current owner steps."""
    if row["kind"] not in {"project", "meal", "shopping"}:
        raise Missing("Recheck this trip first.", "请先按原行程重新查价。")
    task = runtime.tasks.get(db, row["task_id"])
    if task["status"] not in OPEN or task["paused"]:
        raise Missing("This task is closed or paused.", "这条待办已结束或暂停。")
    ids = json.loads(row["events"])
    now = local_now(runtime, task["timezone"])
    for ident in ids:
        found = db.execute(
            "SELECT data FROM events WHERE id=? AND version=1 AND deleted=0", (ident,)
        ).fetchone()
        if not found or datetime.fromisoformat(json.loads(found["data"])["start_local"]) <= now:
            raise Missing(
                "One of these events has started or was edited. I kept the schedule.",
                "有日程已经开始或被修改，原安排保留。",
            )
    data = json.loads(row["brief"])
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
        "events": ids,
        "done": [s["title"] for s in task["steps"] if s["done"]],
    }
    return Brief.model_validate(data), source


def merge(prior, request):
    edits = request.model_dump(exclude_none=True, exclude={"kind", "number"})
    going = prior.model_dump()
    if prior.test_checkout:
        edits.pop("test_checkout", None)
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
        or json.loads(row["events"]) != previous["events"]
        or (previous["events"] and not use_calendar)
    ):
        raise DomainError("PLAN_EVENT_CHANGED", 409)
    original = runtime.tasks.get(db, previous["task"])
    if original["version"] != previous["version"] or original["paused"]:
        raise DomainError("VERSION_CONFLICT", 409)
    for ident in previous["events"]:
        event = runtime.store.event(db, ident)
        if local_now(runtime, event["timezone"]) >= datetime.fromisoformat(event["start_local"]):
            raise DomainError("PLAN_EVENT_CHANGED", 409)
    remove_events(runtime, db, previous["events"])
    update = TaskAction(action="update", task=task, expected_version=previous["version"])
    runtime.tasks.apply_action(db, previous["task"], update, origin="assistant_confirmed")
    return previous["task"]
