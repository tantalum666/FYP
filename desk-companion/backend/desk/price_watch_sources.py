"""Quote the exact classroom basket or trip without creating a payable order."""

import hashlib

from .flight_booking import checkout_source, market_search
from .flight_booking.nuitee_sandbox import AGENCY_SETTLEMENT
from .flight_booking.timetable import departure_day
from .purchase_history import lines_of
from .store import DomainError, encode


TABLES = {"shop": "sandbox_shop_orders", "air": "live_flight_checkouts"}


def identity(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def basket_identity(quote):
    terms = quote["terms"]
    items = terms.get("items") or [terms]
    return sorted((item["product_id"], item["sku"], item["quantity"]) for item in items)


def describe(runtime, kind, row):
    if kind == "shop":
        quote = row.get("quote") or {}
        terms = quote.get("terms") or {}
        lines = lines_of(quote)
        if (
            not row.get("merchant_enrolment")
            or row.get("approved") is not None
            or not lines
            or row["state"] not in {"quoted", "reprice", "expired"}
            or terms.get("currency") != "HKD"
        ):
            raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
        basket = basket_identity(quote)
        digest = identity(
            [
                row["merchant_enrolment"],
                basket,
                quote.get("limits"),
                quote.get("destination"),
                terms.get("rate_id"),
            ]
        )
        label = " + ".join(str(line["name"]) + " × " + str(line["quantity"]) for line in lines)
        return {"label": label, "baseline": terms["total_minor"], "binding": digest}
    market = row.get("market")
    if (
        not market
        or not row.get("active")
        or row.get("approved_minor") is not None
        or row.get("provider") != "nuitee_sandbox"
        or row.get("settlement") != AGENCY_SETTLEMENT
        or row["state"]
        not in {"offers", "review", "seller_only", "market_empty", "searching", "source"}
    ):
        raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
    req = market_search.MarketFlightRequest.model_validate(market)
    if all(
        req.departure < departure_day(runtime.store.clock(), code).isoformat()
        for code in req.origin
    ):
        raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
    fares = [
        o["total_minor"]
        for o in row.get("offers", [])
        if runtime.live_flight_checkouts._payable(row, o)
    ]
    label = "/".join(req.origin) + " → " + "/".join(req.destination) + " · " + req.departure
    if req.return_date:
        label += " / " + req.return_date
    return {
        "label": label,
        "adults": req.adults,
        "bag_kg": req.checked_bag_kg,
        "baseline": min(fares, default=None),
        "binding": identity([market, row.get("account_version")]),
    }


def shop_quote(runtime, row, guard):
    provider = runtime.shop_orders._provider_for(row)
    guard()
    old = row["quote"]
    terms = old["terms"]
    original = old if terms.get("items") else {**old, "terms": {**terms, "items": [terms]}}
    current = provider.requote({"quote": original})

    def shape(quote):
        return (
            basket_identity(quote),
            quote.get("destination"),
            quote["terms"].get("rate_id"),
            quote["terms"].get("currency"),
        )

    if shape(current) != shape(old) or type(current["terms"].get("total_minor")) is not int:
        raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
    return current


def flight_amount(runtime, row, guard, ceiling):
    service = runtime.live_flight_checkouts
    provider = service.nuitee
    provider.require_account(row["account_version"])
    req = market_search.MarketFlightRequest.model_validate(row["market"])
    results = []
    routes = []
    incomplete = False
    for airport in req.routes():
        guard()
        query = req.query(airport)
        try:
            result = provider.search(query, principal=None)
        except DomainError as error:
            if error.code not in {
                "FLIGHT_NUITEE_REQUEST_FAILED",
                "FLIGHT_SUPPLIER_RECEIPT_UNVERIFIED",
                "PRICE_WATCH_QUOTE_UNAVAILABLE",
            }:
                raise
            incomplete = True
            continue
        if result["state"] not in {"offers", "no_verified_offer", "no_offers"}:
            incomplete = True
            continue
        routes.append({**airport, "search_id": result.get("search_id"), "state": result["state"]})
        results.extend(result.get("offers") or [])
    source = {**row, "route_searches": routes}
    if req.avoid_calendar_conflicts:
        results = market_search.calendar_matches(runtime.store, results)
    candidates = sorted(
        (o for o in results if service._payable(source, o)), key=market_search.offer_order
    )
    if not candidates:
        raise DomainError("PRICE_WATCH_QUOTE_UNAVAILABLE", 409)
    quotes = []
    for choice in candidates[:2]:
        terms = market_search.source_for(source, choice)
        guard()
        try:
            result = provider.reprice(
                service._offer_query(source, choice),
                choice["search_id"],
                choice["offer_id"],
                principal=None,
            )
        except DomainError as error:
            if error.code not in {
                "FLIGHT_NUITEE_REQUEST_FAILED",
                "FLIGHT_SUPPLIER_RECEIPT_UNVERIFIED",
                "FLIGHT_NUITEE_RECORD_EXPIRED",
            }:
                raise
            incomplete = True
            continue
        for fresh in result.get("offers") or []:
            if (
                fresh.get("search_id") == choice["search_id"]
                and fresh.get("offer_id") == choice["offer_id"]
                and checkout_source.payable(terms, fresh)
                and (
                    not req.avoid_calendar_conflicts
                    or market_search.calendar_clear(runtime.store, fresh)
                )
            ):
                quotes.append(fresh["total_minor"])
                break
        if quotes and min(quotes) <= ceiling:
            break
    if not quotes:
        raise DomainError("PRICE_WATCH_QUOTE_UNAVAILABLE", 409)
    return min(quotes), "PRICE_WATCH_PARTIAL_AIRPORTS" if incomplete else None


def purchase_review(runtime, kind, original, watch, principal, chat, key, guard):
    ceiling = watch["ceiling"]
    if kind == "shop":
        fresh = shop_quote(runtime, original, guard)
        if fresh["terms"]["total_minor"] > ceiling:
            raise DomainError("PRICE_WATCH_ABOVE_TARGET", 409)
        where = dict(fresh.get("limits") or {})
        where["budget_minor"] = min(where.get("budget_minor") or ceiling, ceiling)
        request = {**(original.get("request") or {}), "budget_minor": where["budget_minor"]}
        quote = {
            **fresh,
            "limits": where,
            "request": request,
            "merchant_enrolment": original["merchant_enrolment"],
        }
        guard()
        return runtime.shop_orders.attach(
            quote,
            key,
            principal,
            chat,
            validate_source=lambda db: guard(db),
            price_watch_origin=original.get("price_watch_origin") or original["id"],
        )
    arguments = dict(original["market"])
    cap = ceiling / 100
    arguments["max_hkd"] = (
        min(arguments["max_hkd"], cap) if arguments.get("max_hkd") is not None else cap
    )
    guard()
    return runtime.live_flight_checkouts.start_market(
        principal,
        chat,
        arguments,
        key,
        provider="nuitee_sandbox",
        agency=True,
        price_watch_origin=original.get("price_watch_origin") or original["id"],
        validate_source=lambda db: guard(db),
    )
