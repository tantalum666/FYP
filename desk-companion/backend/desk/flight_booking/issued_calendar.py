"""Save the reviewed directions of an issued classroom ticket to the private desk calendar."""

from datetime import timedelta
import json

from ..calendar import iso
from ..store import DomainError
from .agency_checkout import ticket_receipt
from .calendar_event import direction_event
from .calendar_fit import check_itineraries
from .calendar_handoff import calendar_command
from .nuitee_sandbox import AGENCY_SETTLEMENT


def directions(row):
    offer = row["offers"][row["selected"] - 1]
    return [(key, offer[key]) for key in ("outbound", "inbound") if offer.get(key)]


def read_issued(service, row):
    if (
        row.get("settlement") != AGENCY_SETTLEMENT
        or row["state"] != "completed"
        or row.get("receipt", {}).get("last_verified")
        or not row.get("card_session")
        or not row.get("selected")
    ):
        raise DomainError("FLIGHT_CALENDAR_UNVERIFIED", 409)
    offer = row["offers"][row["selected"] - 1]
    session = service.nuitee.unseal(row["card_session"])
    checked = ticket_receipt(service.nuitee, session, offer, service._offer_query(row, offer))
    paid = service.agency_card.read(session, offer)
    original = row["receipt"]
    if (
        not checked
        or checked["pnr"] != original.get("pnr")
        or checked["ticket_numbers"] != original.get("ticket_numbers")
        or paid.get("processor_status") != "succeeded"
        or paid.get("charged_minor") != row.get("approved_minor")
        or paid.get("charged_minor") != offer.get("total_minor")
        or paid.get("currency") != offer.get("currency")
    ):
        raise DomainError("FLIGHT_CALENDAR_UNVERIFIED", 409)


def plan(service, db, row):
    legs = directions(row)
    zone = service.store.settings(db)["timezone"]
    fits = check_itineraries(service.store, db, [{"segments": segments} for _, segments in legs])
    return [
        (key, direction_event(segments, row["receipt"]["pnr"], zone), fit)
        for (key, segments), fit in zip(legs, fits, strict=True)
    ]


def snapshot(plan):
    return [
        {"direction": key, "event": create.event.model_dump(mode="json"), "fit": fit}
        for key, create, fit in plan
    ]


def display(service, row, *, conn=None):
    stored = row.get("itinerary_calendar")
    if not stored:
        return {}
    result = []
    if stored["state"] == "saved":
        with service.store.read_snapshot(conn) as db:
            for item in stored["directions"]:
                try:
                    event = service.store.event(db, item["id"])
                except DomainError as error:
                    if error.code != "EVENT_NOT_FOUND":
                        raise
                    event = None
                ref = None
                if event:
                    key = event["start_local"][:16]
                    record = db.execute(
                        "SELECT data FROM exceptions WHERE event_id=? AND occurrence_key=?",
                        (item["id"], key),
                    ).fetchone()
                    exception = json.loads(record[0]) if record else {}
                    if not exception.get("cancelled"):
                        ref = f"calendar:{item['id']}:{key}"
                        event = exception.get("override") or event
                if ref:
                    result.append(
                        {
                            "direction": item["direction"],
                            "status": "saved",
                            "ref": ref,
                            **{k: event[k] for k in ("start_local", "end_local", "timezone")},
                        }
                    )
                else:
                    result.append({"direction": item["direction"], "status": "removed"})
        return {"itinerary_calendar": {"state": "saved", "directions": result}}
    for item in stored["directions"]:
        result.append(
            {
                "direction": item["direction"],
                "fit": item["fit"],
                **{k: item["event"][k] for k in ("title", "start_local", "end_local", "timezone")},
            }
        )
    return {
        "itinerary_calendar": {
            "state": "preview",
            "directions": result,
            "expires": stored["expires"],
            "expired": stored["expires"] <= iso(service.store.clock()),
        }
    }


def act(service, principal, row, action, version):
    owner = service.owner(principal)
    prior = row.get("itinerary_calendar")
    if prior and prior["state"] == "saved":
        return service._view(row)
    if row["version"] != version or not row.get("active"):
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
    if action == "calendar_save" and not prior:
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
    # These calls only retrieve the original ticket and charge. Calendar actions
    # must never advance supplier booking or capture a payment.
    try:
        read_issued(service, row)
    except (ValueError, KeyError, TypeError, IndexError):
        raise DomainError("FLIGHT_CALENDAR_UNVERIFIED", 409) from None

    with service.store.connection(write=True) as db:
        service.runtime.personal_context.require_owner_transaction(db, principal)
        current = db.execute(
            "SELECT 1 FROM live_flight_checkouts WHERE id=? AND owner=? AND chat!='' AND serial=?",
            (row["id"], owner, row["_serial"]),
        ).fetchone()
        if not current:
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        wanted = plan(service, db, row)
        proposal = snapshot(wanted)
        now = service.store.clock()
        current_preview = (
            prior and prior.get("directions") == proposal and prior.get("expires", "") > iso(now)
        )
        if not current_preview:
            row["itinerary_calendar"] = {
                "state": "preview",
                "directions": proposal,
                "expires": iso(now + timedelta(minutes=5)),
            }
        elif action == "calendar_save":
            links = []
            for key, create, _ in wanted:
                inserted = service.store.insert_events(db, create, "assistant")
                links.append({"direction": key, "id": inserted["event_ids"][0]})
            row["itinerary_calendar"] = {"state": "saved", "directions": links}
            service.store.reconcile_reminders(db)
            service.store.bump(db)
        if not current_preview or action == "calendar_save":
            row["version"] += 1
            service._write_row(db, row)
    return service._view(row)


def chat_turn(runtime, payload, principal, chat):
    if (
        not chat
        or not principal
        or principal.get("kind") != "owner"
        or payload.attachment_ids
        or chat.attachment_ids
        or payload.selected_commerce_card
        or payload.flight_review
        or payload.shopping_review
    ):
        return None
    command = calendar_command(payload.message)
    if command not in {"preview", "save", "read"}:
        return None
    service = runtime.live_flight_checkouts
    rows = [
        row
        for row in service._rows(principal, chat.id)
        if row.get("active")
        and row.get("task_id") == chat.task_id
        and row.get("settlement") == AGENCY_SETTLEMENT
        and row["state"] == "completed"
    ]
    if not rows:
        return None
    with service.store.connection() as db:
        old = db.execute(
            "SELECT 1 FROM sandbox_flight_bookings WHERE owner=? AND chat=? "
            "AND json_extract(data,'$.task_id') IS ? AND json_extract(data,'$.state')='completed' LIMIT 1",
            (chat.owner, chat.id, chat.task_id),
        ).fetchone()
    zh = payload.language == "zh" or "日历" in payload.message or "日曆" in payload.message
    if old or len(rows) != 1:
        return {
            "kind": "clarify",
            "mode": "local",
            "saved": False,
            "message": "请从要保存的客票上选择「加入日历」。"
            if zh
            else "Choose Add to calendar on the ticket you want.",
        }
    row = rows[0]
    if command == "read" or (command == "save" and not row.get("itinerary_calendar")):
        action = None
    else:
        action = "calendar_" + command
    try:
        view = (
            service.action(principal, chat.id, row["id"], action, row["version"])
            if action
            else service.view(principal, chat.id, row["id"])
        )
    except DomainError as error:
        if error.code not in {
            "FLIGHT_CALENDAR_UNVERIFIED",
            "FLIGHT_NUITEE_REQUEST_FAILED",
            "FLIGHT_AGENCY_PAYMENT_UNAVAILABLE",
            "FLIGHT_LIVE_REVIEW_CHANGED",
        }:
            raise
        return {
            "kind": "clarify",
            "saved": False,
            "mode": "local",
            "message": "暂时无法核对这张票和日程，请打开原客票再查。"
            if zh
            else "Open the original ticket to recheck the itinerary and payment.",
        }
    state = (view.get("itinerary_calendar") or {}).get("state")
    if state == "saved":
        message = (
            "已核对原客票对应的日历记录。"
            if zh
            else "The ticket now shows its linked calendar entries."
        )
    elif state == "preview":
        message = (
            "请核对每段行程和日历时区，然后确认保存。"
            if zh
            else "Review each direction and calendar time zone before saving."
        )
    else:
        message = (
            "这张票尚未保存到日历。可以从原客票预览。"
            if zh
            else "This ticket has no linked calendar events yet. Open its calendar preview."
        )
    return {
        "kind": "live_flight_checkout",
        "mode": "local",
        "saved": state == "saved",
        "conversation_id": chat.id,
        "message": message,
        "live_flight_checkout": view,
    }
