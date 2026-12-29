"""Nuitée sandbox alerts for one owner-selected, still-unpaid room."""

from datetime import date

from .calendar import iso
from .price_watch_sources import identity
from .recall import zone_of
from .store import DomainError

ROOM_KEYS = ("hotel", "room", "board", "refundable_tag")


def selected(runtime, order):
    number = order.get("selected")
    quote = order.get("quote") or {}
    if (
        order.get("approved") is not None
        or order["state"] != "review"
        or type(number) is not int
        or not 1 <= number <= len(order["options"])
        or not order.get("nationality")
        or quote.get("currency") != "HKD"
        or type(quote.get("amount_minor")) is not int
        or quote["amount_minor"] <= 0
        or date.fromisoformat(order["stay"]["checkin"])
        < runtime.store.clock().astimezone(zone_of(runtime)).date()
    ):
        raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
    option = order["options"][number - 1]
    if (
        not option.get("hotel")
        or not option.get("room")
        or any((option.get(key) or "") != (quote.get(key) or "") for key in ROOM_KEYS[1:])
    ):
        raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
    runtime.hotel_checkouts.card.require_account(order["account_version"])
    return option


def describe(runtime, order):
    option = selected(runtime, order)
    stay = order["stay"]
    label = " · ".join(
        v
        for v in (
            option["name"],
            stay["checkin"] + " → " + stay["checkout"],
            option["room"],
            option.get("board"),
            option.get("refundable_tag"),
        )
        if v
    )
    return {
        "label": "Nuitée · " + label,
        "source_version": order["version"],
        "adults": stay["adults"],
        "baseline": order["quote"]["amount_minor"],
        # A new rate token or amount is expected. Everything else stays pinned.
        "binding": identity(
            [
                stay,
                order["selected"],
                order["account_version"],
                order["nationality"],
                [option.get(k) for k in ROOM_KEYS],
            ]
        ),
    }


def fresh_rate(runtime, order, guard):
    """Read rates only. Do not construct a new booking or prebook in a worker."""
    option = selected(runtime, order)
    guard()
    fresh = runtime.hotel_checkouts._refresh_option(order, order["nationality"], option)
    guard()
    if (
        not fresh.get("offer")
        or type(fresh.get("amount_minor")) is not int
        or fresh["amount_minor"] <= 0
        or any(fresh.get(k) != option.get(k) for k in ROOM_KEYS)
    ):
        raise DomainError("HOTEL_RATE_UNAVAILABLE", 409)
    return fresh


def reopen(watches, principal, task, ident):
    """Explicit owner action in the private form. Renew only the same original review."""
    service = watches.runtime.hotel_checkouts

    def guard(connection=None):
        if connection is None:
            with watches.store.connection() as db:
                return guard(db)
        watch = watches._own(connection, principal, task, ident)
        if watch["kind"] != "hotel" or watch["state"] not in {"matched", "ready"}:
            raise DomainError("PRICE_WATCH_INACTIVE", 409)
        return watch, watches._authorized(connection, watch)

    with service.lock:
        watch, original = guard()
        current = fresh_rate(watches.runtime, original, guard)
        if current["amount_minor"] > watch["ceiling"]:
            raise DomainError("PRICE_WATCH_ABOVE_TARGET", 409)
        if current["amount_minor"] != original["quote"]["amount_minor"] or original.get(
            "expires", ""
        ) <= iso(watches.store.clock()):
            service.select(
                principal,
                watch["chat"],
                original["id"],
                original["version"],
                original["selected"],
                watched_rate=current,
                ceiling=watch["ceiling"],
                guard=guard,
            )
        guard()
        return {"id": original["id"], "chat": watch["chat"]}
