"""Single-ticket evidence, asynchronous settlement and an expiring test merchant."""

import pytest

from desk.flight_booking.nuitee_travellers import PASSENGER
from desk.flight_booking.shortlist import plain_offer_selection
from test_classroom_flight import agency, status  # noqa: F401


@pytest.mark.parametrize("words", ["就买第一班吧", "那就幫我訂第一班", "那选第一班吧"])
def test_short_flight_reply_is_a_review_only(words):
    assert plain_offer_selection(words) == 1
    assert plain_offer_selection("别" + words) is None
    assert plain_offer_selection(words + "，不，第二班") is None
    assert plain_offer_selection(words + "，但要加件行李") is None


@pytest.mark.parametrize("change", ["wrong_holder", "wrong_index", "missing_name", "correct"])
def test_single_ticket_cannot_contradict_booking_passenger(agency, change):  # noqa: F811
    client, path, approval, air, merchant, _ = agency
    ticket = dict(PASSENGER, passengerIndex=0, status="issued", ticketNumber="9990000000001")
    if change == "wrong_holder":
        ticket["lastName"] = "Other"
    elif change == "wrong_index":
        ticket["passengerIndex"] = 1
    elif change == "missing_name":
        del ticket["firstName"]
    air.issued_tickets = [ticket]
    result = client.post(path + "/agency-test-purchase", json=approval).json()
    assert len(air.orders) == 1
    if change == "correct":
        assert result["state"] == "completed" and result["receipt"]["charged_minor"] == 120000
        assert len(merchant.writes) == 3
    else:
        assert not any(p.endswith("/capture") for p, _ in merchant.writes)
        assert result["state"] == "needs_attention" and not result["receipt"].get("ticket_numbers")


def test_merchant_expired_between_ticket_and_hold_keeps_original_readable(agency):  # noqa: F811
    client, path, approval, air, merchant, _ = agency
    service = client.app.state.runtime.live_flight_checkouts
    air.issued = False
    first = client.post(path + "/agency-test-purchase", json=approval).json()
    assert first["state"] == "processing" and first["receipt"]["held_minor"] == 120000
    before = list(merchant.writes)
    assert len(before) == 2
    service.test_merchant_expires = service.store.clock().date()
    air.issued = True
    later = status(client, path, approval)
    assert merchant.writes == before and len(air.orders) == 1
    assert later["receipt"]["ticket_numbers"] == ["9990000000001"]
    assert not later["receipt"].get("charged_minor") and later["state"] == "needs_attention"
    check = client.get("/api/assistant/purchases/air/" + first["id"] + "?verify=true")
    assert check.is_success and check.json()["status"] == "ticketed_held"
    assert check.json()["charged_minor"] is None and merchant.writes == before
