"""Open only a previously selected supplier offer in Alice's existing review path."""

from ..calendar import iso
from ..flight_booking import live_chat, market_search
from ..flight_booking.nuitee_sandbox import AGENCY_SETTLEMENT, NAME, PRODUCTION
from ..store import DomainError
from .inventory import room_query
from .places import locate
from .presentation import problem, say


def open_review(runtime, principal, chat, plan, number, action, language, check):
    zh = language == "zh"
    item = plan.options[number - 1][0]
    sandbox = plan.query.environment == "sandbox"
    ticket = f"itinerary/{chat.owner}/{chat.id}/{plan.id}/{number}/{action}"
    if action == "hotel":
        if not sandbox or not item.hotel.get("offer") or not item.batch.hotel_version:
            return problem("no_handoff", zh)
        service = runtime.hotel_checkouts
        query = room_query(plan.query, locate(plan.query.destination)[0], item.batch.window)
        option = {
            key: item.hotel[key]
            for key in ("hotel", "name", "amount_minor", "offer", "room", "board", "refundable_tag")
            if key in item.hotel
        }
        with service.lock:
            check()
            view = service.attach(
                principal,
                chat,
                ticket,
                query,
                item.batch.hotel_version,
                [option],
                validate_source=check,
            )
        return {
            **say(
                "这套方案的原房型已列出。选中后由酒店重新核价，尚未订房。"
                if zh
                else "Here is the original room. Select it to recheck the price. No booking made."
            ),
            "hotel_checkout": view,
        }

    service = runtime.live_flight_checkouts
    fare, window = item.fare, item.batch.window
    request = market_search.MarketFlightRequest(
        origin=[plan.origin],
        destination=[item.airport],
        departure=window.start.isoformat(),
        return_date=window.end.isoformat(),
        adults=plan.query.adults,
        checked_bag_kg=plan.query.checked_bag_kg,
        nonstop=bool(plan.query.nonstop),
        avoid_calendar_conflicts=True,
    )
    provider = service.nuitee if sandbox else service.production_rates
    provider.require_account(fare["account_version"])
    now = runtime.store.clock()
    data = market_search.initial(request, now)
    data.update(
        provider=NAME if sandbox else PRODUCTION,
        account_version=fare["account_version"],
        opened_at=iso(now),
        offers=[fare],
    )
    data["route_searches"][0].update(
        state="offers", offers=[fare], matched_count=1, search_id=fare["search_id"]
    )
    if sandbox and service.test_purchase_available:
        data["settlement"] = AGENCY_SETTLEMENT
    with service.lock:
        check()
        row = service.insert(data, ticket, principal, chat, state="offers", validate_source=check)
        if row["provider"] != data["provider"] or not service._sync_source(principal, row):
            raise DomainError("LIVE_FLIGHT_REVIEW_CHANGED", 409)
        view = service._view(row)
    return live_chat.reply(view, chat, "", language)
