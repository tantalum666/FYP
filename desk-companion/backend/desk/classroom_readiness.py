"""Check the teacher's live rehearsal products and trip using price-only operations."""

from datetime import timedelta

from .flight_booking.market_search import MarketFlightRequest
from .flight_booking.nuitee_sandbox import AGENCY_SETTLEMENT
from .flight_booking.timetable import departure_day
from .price_watch_sources import flight_amount
from .shop_checkout.terms import ShopQuery
from .store import DomainError


def quote_demo(runtime):
    store = runtime.shop_orders.classroom_provider
    flight = runtime.live_flight_checkouts
    if not store or not flight.classroom or not flight.agency_card:
        raise DomainError("CLASSROOM_COMMERCE_DISABLED", 409)
    sku = "FYP-CLASS-A5-DOT"
    basket = store.quote(ShopQuery(product=sku, quantity=1, currency="HKD"))
    terms = basket["terms"]
    items = terms.get("items") or [terms]
    if (
        len(items) != 1
        or items[0].get("sku") != sku
        or items[0].get("quantity") != 1
        or terms.get("currency") != "HKD"
        or type(terms.get("total_minor")) is not int
        or terms["total_minor"] <= 0
    ):
        raise DomainError("CLASSROOM_BASKET_UNVERIFIED", 409)
    day = departure_day(runtime.store.clock(), "HKG") + timedelta(days=14)
    trip = MarketFlightRequest(
        origin=["HKG"],
        destination=["NRT"],
        departure=day.isoformat(),
        return_date=(day + timedelta(days=5)).isoformat(),
        adults=1,
        checked_bag_kg=20,
    )
    row = {
        "market": trip.model_dump(mode="json"),
        "provider": "nuitee_sandbox",
        "settlement": AGENCY_SETTLEMENT,
        "account_version": flight.nuitee.require_account(),
    }
    total, _ = flight_amount(runtime, row, lambda: None, 10**9)
    return {
        "environment": "classroom",
        "currency": "HKD",
        "shopping": {
            "sku": sku,
            "quantity": 1,
            "item_subtotal_minor": terms["subtotal_minor"],
            "shipping_minor": terms["shipping_minor"],
            "total_minor": terms["total_minor"],
        },
        "flight": {
            "origin": "HKG",
            "destination": "NRT",
            "departure": trip.departure,
            "return_date": trip.return_date,
            "adults": 1,
            "verified_checked_kg_at_least": 20,
            "repriced_party_total_minor": total,
        },
        "traveller_payment_method": "test Visa 4242",
    }
