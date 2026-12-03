"""Remove only the buyer-reviewed, untouched desk events linked to a cancelled ticket."""

import hashlib

from ..store import DomainError, encode
from .agency_cancellation import FINAL
from .calendar_event import direction_event
from .issued_calendar import directions
from .nuitee_sandbox import AGENCY_SETTLEMENT


def eligible_booking(row):
    return (
        row.get("settlement") == AGENCY_SETTLEMENT
        and row.get("cancellation", {}).get("airline_status") in FINAL
        and (row.get("itinerary_calendar") or {}).get("state") == "saved"
    )


def original_events(service, db, row):
    stored = row["itinerary_calendar"]
    legs = dict(directions(row))
    original = row["receipt"]["pnr"]
    targets = []
    kept = 0
    removed = 0
    for item in stored["directions"]:
        try:
            event = service.store.event(db, item["id"])
        except DomainError as error:
            if error.code != "EVENT_NOT_FOUND":
                raise
            removed += 1
            continue
        untouched = (
            event["version"] == 1
            and event.get("origin") == "assistant"
            and not event.get("provider")
            and not event.get("external_id")
            and not db.execute(
                "SELECT 1 FROM exceptions WHERE event_id=? LIMIT 1", (event["id"],)
            ).fetchone()
        )
        if untouched:
            try:
                expected = direction_event(
                    legs[item["direction"]], original, event["timezone"]
                ).event.model_dump(mode="json")
                untouched = all(event.get(k) == v for k, v in expected.items())
            except (KeyError, TypeError, ValueError, OverflowError):
                untouched = False
        if not untouched:
            kept += 1
            continue
        targets.append(
            {
                "id": event["id"],
                "version": event["version"],
                "direction": item["direction"],
                "start_local": event["start_local"],
                "timezone": event["timezone"],
                "title": event["title"],
            }
        )
    mark = hashlib.sha256(encode([row["id"], targets]).encode()).hexdigest()
    public = [{k: v for k, v in item.items() if k not in {"id", "version"}} for item in targets]
    return targets, {
        "directions": public,
        "kept": kept,
        "removed": removed,
        "token": mark if targets else None,
    }


def display(service, row):
    if not eligible_booking(row):
        return {}
    with service.store.connection() as db:
        _, result = original_events(service, db, row)
    return {"calendar_cleanup": result}


def remove(service, principal, chat, ident, version, token):
    with service.lock:
        row = service._get(ident, service.owner(principal), chat)
        if not row.get("active") or not eligible_booking(row):
            raise DomainError("FLIGHT_CALENDAR_UNVERIFIED", 409)
        if row["itinerary_calendar"].get("cleanup_review") == token:
            return service._view(row)
        if row["version"] != version:
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        with service.store.connection(write=True) as db:
            service.runtime.personal_context.require_owner_transaction(db, principal)
            targets, review = original_events(service, db, row)
            if not targets or review["token"] != token:
                raise DomainError("FLIGHT_CALENDAR_CLEANUP_CHANGED", 409)
            for target in targets:
                change = db.execute(
                    "UPDATE events SET deleted=1,version=version+1 WHERE id=? AND version=? AND deleted=0",
                    (target["id"], target["version"]),
                )
                if change.rowcount != 1:
                    raise DomainError("FLIGHT_CALENDAR_CLEANUP_CHANGED", 409)
                service.store.record(
                    db, "delete", target["id"], {"scope": "series", "source": "cancelled_flight"}
                )
            service.store.reconcile_reminders(db)
            service.store.bump(db)
            row["itinerary_calendar"] = {**row["itinerary_calendar"], "cleanup_review": token}
            row["version"] += 1
            service._write_row(db, row)
        return service._view(row)
