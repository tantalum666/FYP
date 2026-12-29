"""One explicit confirmation, a single transaction and readback of the resulting objects."""

import json
import re
from datetime import UTC, datetime

from .. import purchase_history
from ..calendar import iso
from ..conversation import Conversations
from ..schemas import CreateEvents
from ..store import DomainError, encode
from ..tasks import OPEN, TaskAction, TaskInput
from . import amendments, tracking
from .agenda import Missing, verify


def receipts(runtime, principal, parent, guard, words):
    if not re.search(r"订单|回执|收据|付款|支付|付款结果|order|payment|receipt", words, re.I):
        raise Missing("Which order should I verify?", "想核实哪一笔订单？")
    kind = (
        "hotels"
        if re.search("酒店|订房|hotel", words, re.I)
        else "flights"
        if re.search("机票|航班|flight", words, re.I)
        else "shop"
        if re.search("购物|商品|shop", words, re.I)
        else "all"
    )
    orders = []
    for row in purchase_history.listing(runtime, principal, parent, kind, limit=3)["purchases"]:
        guard()
        item = {k: row.get(k) for k in ("source", "at", "currency", "approved_minor", "provider")}
        item["status"] = "unverified"
        if row.get("can_verify"):
            try:
                status = purchase_history.detail(
                    runtime, principal, parent, row["source"], row["id"], refresh=True
                )
            except DomainError:
                guard()
            else:
                item.update(
                    {
                        k: status.get(k)
                        for k in (
                            "verified_at",
                            "charged_minor",
                            "payment_basis",
                            "held_minor",
                            "refund_minor",
                            "status",
                        )
                    }
                )
        orders.append(item)
    return orders


def owned(runtime, db, principal, parent, ident):
    runtime.personal_context.require_owner_transaction(db, principal)
    if parent and runtime.tasks.get(db, parent)["status"] not in OPEN:
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    row = db.execute(
        "SELECT * FROM personal_arrangements WHERE id=? AND parent IS ?", (ident, parent)
    ).fetchone()
    if not row:
        raise DomainError("PLAN_NOT_FOUND", 404)
    return row


def view(runtime, db, row):
    task = runtime.tasks.get(db, row["task_id"])
    events = []
    changed = False
    for event_id in json.loads(row["events"]):
        try:
            event = runtime.store.event(db, event_id)
        except DomainError:
            changed = True
            continue
        changed |= event["version"] != 1
        events.append(
            {
                k: event[k]
                for k in (
                    "id",
                    "version",
                    "title",
                    "start_local",
                    "end_local",
                    "timezone",
                    "busy",
                    "reminder_minutes",
                    "notes",
                    "location",
                )
            }
        )
    active = tracking.authorized(runtime, db, row)
    result = {
        "id": row["id"],
        "kind": row["kind"],
        "stage": "saved",
        "task_id": task["id"],
        "version": task["version"],
        "title": task["title"],
        "status": task["status"],
        "paused": task["paused"],
        "next_check": task["next_check_at"],
        "steps": task["steps"],
        "next_step": task["next_step"],
        "due": task["due_local"],
        "in_calendar": bool(events),
        "events": events,
        "event_changed": changed,
        "timezone": task["timezone"],
        "watching": active,
        "created": row["created"],
    }
    if row["kind"] == "trip" and row["brief"] != "{}":
        spec = json.loads(row["brief"])
        result.update(
            target_minor=spec["target"],
            initial_minor=spec["initial"],
            mode=spec["query"]["environment"],
            itinerary=spec.get("itinerary"),
            party=spec["query"]["adults"],
            bag=spec["query"].get("checked_bag_kg"),
            route=f"{spec['query']['origin']} ⇄ {spec['airport']}",
            checked=row["checked"],
            observation=json.loads(row["result"]) if row["result"] else None,
            expires=iso(datetime.fromtimestamp(row["expires"], UTC)) if active else None,
            next_price_check=iso(datetime.fromtimestamp(row["next_check"], UTC))
            if active
            else None,
            can_renew=not active
            and not changed
            and not task["paused"]
            and task["status"] in OPEN
            and spec["start"] > iso(runtime.store.clock())
            and runtime.data.preferences(db)["proactivity"] != "off",
            across_logins=bool(active and tracking.is_standing(db, row["id"])),
        )
    return result


def listing(runtime, db, principal, parent):
    runtime.personal_context.require_owner_transaction(db, principal)
    if parent and runtime.tasks.get(db, parent)["status"] not in OPEN:
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    rows = db.execute(
        """SELECT p.* FROM personal_arrangements p JOIN tasks t ON t.id=p.task_id
                  WHERE parent IS ? AND t.status IN ('todo','waiting','in_progress')
                  ORDER BY p.created DESC,p.id DESC LIMIT 20""",
        (parent,),
    ).fetchall()
    return [view(runtime, db, row) for row in rows]


def create(runtime, db, entry, principal, choice):
    draft, ident, scope = entry.draft, entry.id, entry.scope
    use_calendar = bool(draft.events) and choice.calendar is True
    watch = choice.watch is True and draft.tracking is not None
    if choice.watch and not draft.tracking:
        raise DomainError("VALIDATION_FAILED", 422)
    if db.execute("SELECT 1 FROM personal_arrangements WHERE id=?", (ident,)).fetchone():
        raise DomainError("PLAN_ALREADY_SAVED", 409)
    if use_calendar or watch:
        verify(runtime, principal, draft, db=db)
    task = draft.task
    if not choice.reminders:
        task = task.model_copy(update={"check_in_local": None, "follow_up_enabled": False})
    if draft.tracking:
        # A renewed quote of the same trip must not generate duplicate alerts and reminders.
        for row in db.execute("""SELECT p.brief FROM personal_arrangements p JOIN tasks t ON t.id=p.task_id
                         WHERE p.kind='trip' AND t.status IN ('todo','waiting','in_progress')"""):
            older = json.loads(row[0])
            if (
                older.get("fare") == draft.tracking["fare"]
                and older.get("room") == draft.tracking["room"]
            ):
                raise DomainError("PLAN_ALREADY_SAVED", 409)
    prior = draft.replacement
    if prior:
        task_id = amendments.apply(runtime, db, prior, task, use_calendar)
        ident = prior["id"]
    else:
        task_id = runtime.tasks.insert_task(db, task, origin="assistant_confirmed")["id"]
    events = list(prior["kept"]) if prior else []
    if use_calendar:
        for event in draft.events:
            if not choice.reminders:
                event = event.model_copy(update={"reminder_minutes": []})
            result = runtime.store.insert_events(
                db, CreateEvents(event=event), "assistant_confirmed"
            )
            events.extend(result["event_ids"])
    saved = draft.tracking or {}
    if entry.brief.kind == "shopping":
        # Retain the buyer's own request, never a seller response, product ID or checkout URL.
        saved = entry.brief.model_dump(
            mode="json",
            exclude_none=True,
            include={"kind", "items", "budget_hkd", "day", "at", "prep_minutes", "skip_defaults"},
        )
        if draft.summary.get("test_only"):
            saved["test_checkout"] = True
    elif entry.brief.kind in {"project", "meal"}:
        saved = entry.brief.model_dump(mode="json", exclude_none=True, exclude={"steps", "title"})
        if draft.items:
            saved["phase_count"] = draft.summary["phase_count"]
        saved["minutes"] = round(
            (draft.events[0].end_local - draft.events[0].start_local).total_seconds() / 60
        )
        saved["sessions"] = len(draft.events)
        if not choice.reminders:
            saved["prep_minutes"] = 0
    if prior:
        db.execute(
            "UPDATE personal_arrangements SET events=?,brief=? WHERE id=?",
            (encode(events), encode(saved), ident),
        )
        db.execute(
            """UPDATE conversation_messages SET proposal_id=?
                      WHERE proposal_kind='personal_plan' AND proposal_id=?""",
            (ident, entry.id),
        )
        return {"saved": True, "id": ident}
    db.execute(
        """INSERT INTO personal_arrangements(id,task_id,parent,kind,events,brief,created)
               VALUES(?,?,?,?,?,?,?)""",
        (
            ident,
            task_id,
            scope.task_id,
            entry.brief.kind,
            encode(events),
            encode(saved),
            iso(runtime.store.clock()),
        ),
    )
    if watch:
        tracking.enable(
            runtime,
            db,
            ident,
            draft.tracking,
            scope,
            extended=choice.across_logins,
            cutoff=draft.extended_until,
        )
    return {"saved": True, "id": ident}


def action(runtime, db, row, choice, scope):
    task = runtime.tasks.get(db, row["task_id"])
    if choice.action == "stop":
        tracking.stop(runtime, db, row)
        return
    if task["version"] != choice.version or task["status"] not in OPEN:
        raise DomainError("VERSION_CONFLICT", 409)
    if choice.action == "renew":
        if row["kind"] != "trip" or not view(runtime, db, row).get("can_renew"):
            raise DomainError("PLAN_WATCH_SCOPE_CHANGED", 409)
        tracking.stop(runtime, db, row)
        tracking.enable(runtime, db, row["id"], json.loads(row["brief"]), scope)
        return
    if choice.action == "step":
        if not choice.step or choice.step > len(task["steps"]) or choice.done is None:
            raise DomainError("VALIDATION_FAILED", 422)
        data = {k: task[k] for k in TaskInput.model_fields}
        data["steps"][choice.step - 1]["done"] = choice.done
        data["next_step"] = next((item["title"] for item in data["steps"] if not item["done"]), "")
        if task["next_check_at"] is None or task["next_check_at"] <= iso(runtime.store.clock()):
            data.update(check_in_local=None, follow_up_enabled=False)
        change = TaskAction(
            action="update", expected_version=task["version"], task=TaskInput.model_validate(data)
        )
    elif choice.action in {"complete", "undo"}:
        if choice.action == "undo":
            _, future = amendments.split_blocks(runtime, db, json.loads(row["events"]))
            amendments.remove_events(runtime, db, future)
        tracking.stop(runtime, db, row)
        db.execute(
            "UPDATE personal_arrangements SET brief='{}',checked=NULL,result=NULL WHERE id=?",
            (row["id"],),
        )
        change = TaskAction(
            action="complete" if choice.action == "complete" else "cancel",
            expected_version=task["version"],
        )
    else:
        raise DomainError("VALIDATION_FAILED", 422)
    runtime.tasks.apply_action(db, task["id"], change, origin="assistant_confirmed")


def request_for(principal, ident, choice):
    return {
        "type": "personal_arrangement",
        "owner": Conversations.owner(principal),
        "id": ident,
        "choice": choice.model_dump(mode="json"),
    }
