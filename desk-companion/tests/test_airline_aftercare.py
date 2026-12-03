"""Original-booking cancellation, original-card refund and lost acknowledgement behavior."""

from urllib.parse import parse_qs

from fastapi.testclient import TestClient
import httpx
import pytest

from test_classroom_flight import agency  # noqa: F401


class Aftercare:
    def __init__(self, client, airline, merchant):
        self.airline, self.merchant = airline, merchant
        self.original_bank = merchant.handle
        self.cancels = 0
        self.refund_posts = 0
        self.outcome = "CANCELLED_WITH_CHARGES"
        self.booking_status = "CONFIRMED"
        self.destination = "original_payment"
        self.proposed = 150.25
        self.return_amount = 100.25
        self.submitted_refund = None
        self.drop_air = self.drop_stripe = False
        self.lag = False
        self.air_transport = httpx.MockTransport(self.flight)
        client.app.state.runtime.live_flight_checkouts.nuitee.transport = self.air_transport
        merchant.handle = self.bank

    def flight(self, req):
        path = req.url.path
        if path.endswith("/cancellations"):
            if req.method == "POST":
                assert not req.content
                self.cancels += 1
                if not self.lag:
                    self.booking_status = self.outcome
                if self.drop_air:
                    return httpx.Response(503)
                return httpx.Response(
                    202 if self.lag else 200,
                    json={
                        "data": {
                            "bookingId": "testbooking",
                            "status": self.booking_status,
                            "currency": "HKD",
                            "refund_amount": self.return_amount,
                            "cancellation_fee": 1099.75,
                            "destination": self.destination,
                        }
                    },
                )
            data = self.airline.handle(req).json()
            data["data"][0]["refund"]["display"]["amount"] = self.proposed
            data["data"][0]["destination"] = self.destination
            return httpx.Response(200, json=data)
        response = self.airline.handle(req)
        if path.endswith("/bookings/testbooking"):
            data = response.json()
            data["data"][0]["booking"]["status"] = self.booking_status
            return httpx.Response(200, json=data)
        return response

    def bank(self, req):
        route = req.url.path.split("/v1/")[1]
        if route == "refunds":
            if req.method == "GET":
                assert req.url.params["charge"] == "ch_original"
                return httpx.Response(
                    200,
                    json={
                        "object": "list",
                        "has_more": False,
                        "data": [self.submitted_refund] if self.submitted_refund else [],
                    },
                )
            data = parse_qs(req.content.decode())
            binding = self.merchant.pi["metadata"]["alice_review"]
            assert data == {
                "payment_intent": ["pi_original"],
                "amount": [str(round(self.return_amount * 100))],
                "metadata[alice_cancellation]": [binding],
            }
            assert (
                req.headers["idempotency-key"]
                == "fyp-classroom-flight-cancellation-refund-" + binding
            )
            self.refund_posts += 1
            self.submitted_refund = {
                "id": "re_test123",
                "object": "refund",
                "status": "succeeded",
                "amount": int(data["amount"][0]),
                "currency": "hkd",
                "charge": "ch_original",
                "payment_intent": "pi_original",
                "metadata": {"alice_cancellation": binding},
            }
            if self.drop_stripe:
                return httpx.Response(503)
            return httpx.Response(200, json=self.submitted_refund)
        if route == "refunds/re_test123":
            return httpx.Response(200, json=self.submitted_refund)
        response = self.original_bank(req)
        if route == "charges/ch_original" and self.submitted_refund:
            d = response.json()
            d["amount_refunded"] = self.submitted_refund["amount"]
            return httpx.Response(200, json=d)
        return response


@pytest.fixture
def ticket(agency):  # noqa: F811 - shared real checkout fixtures.
    c, path, approval, air, merchant, restart = agency
    paid = c.post(path + "/agency-test-purchase", json=approval).json()
    assert paid["receipt"]["charged_minor"] == 120000
    fake = Aftercare(c, air, merchant)
    preview = c.post(
        path + "/actions",
        json={
            "conversation_id": approval["conversation_id"],
            "version": paid["version"],
            "action": "refund_quote",
        },
    )
    assert preview.status_code == 200
    quote = preview.json()
    req = {
        "conversation_id": approval["conversation_id"],
        "version": quote["version"],
        "expires": quote["refund_estimate"]["expires"],
        "currency": "HKD",
        "refund_minor": 15025,
        "penalty_minor": 104975,
        "confirm_cancel_all_test_tickets": True,
        "accept_possible_zero_refund": True,
    }
    return c, path, fake, req, restart


def cancel(c, path, req):
    return c.post(path + "/agency-test-cancellation", json=req)


def check(c, path, req):
    return c.post(
        path + "/actions",
        json={
            "conversation_id": req["conversation_id"],
            "version": req["version"],
            "action": "status",
        },
    ).json()


def test_actual_final_cash_amount_and_original_card_then_read_back_archive_without_writing(ticket):
    c, path, f, req, _ = ticket
    assert not f.cancels and not f.refund_posts
    incomplete = {**req, "accept_possible_zero_refund": False}
    assert cancel(c, path, incomplete).status_code == 422
    original = cancel(c, path, req)
    assert original.status_code == 200, original.text
    view = original.json()
    assert view["state"] == "air_cancelled"
    result = view["cancellation"]
    assert result["stage"] == "refunded" and result["final"]["refund_minor"] == 10025
    assert result["card_refunded_minor"] == 10025 and result["net_minor"] == 109975
    assert cancel(c, path, req).json() == view
    assert check(c, path, req)["cancellation"] == result
    key = path.rsplit("/", 1)[1]
    archived = c.get("/api/assistant/purchases/air/" + key, params={"verify": "true"})
    assert archived.status_code == 200, archived.text
    assert archived.json()["status"] == "air_cancelled" and archived.json()["net_minor"] == 109975
    assert archived.json()["verified_at"] and archived.json()["airline_cancel_stage"] == "refunded"
    assert archived.json()["review_conversation"] == req["conversation_id"]
    for index, words in enumerate(("刚才那张机票的退款到账了吗？", "实际退到卡里多少，那张机票？")):
        message = c.post(
            "/api/assistant/messages",
            headers={"X-Operation-Id": f"settled-air-refund-{index}"},
            json={"message": words, "conversation_id": req["conversation_id"], "language": "zh"},
        )
        assert message.is_success and "100.25" in message.json()["message"]
        assert message.json()["live_flight_checkout"]["cancellation"]["stage"] == "refunded"
    assert f.cancels == f.refund_posts == 1


def test_price_change_and_another_owner_cannot_cancel_old_review(ticket):
    c, path, f, req, _ = ticket
    other = TestClient(c.app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    assert cancel(other, path, req).status_code in {401, 403, 404}
    f.proposed = 10.00
    update = cancel(c, path, req).json()
    assert update["state"] == "completed" and update["refund_estimate"]["refund_minor"] == 1000
    assert cancel(c, path, req).status_code == 409 and f.cancels == f.refund_posts == 0


def test_an_out_of_order_airline_read_keeps_the_last_confirmed_refund_and_cannot_reopen_ticket(
    ticket,
):
    c, path, f, req, _ = ticket
    final = cancel(c, path, req).json()
    assert final["cancellation"]["card_refunded_minor"] == 10025
    f.booking_status = "CONFIRMED"
    wrong = c.post(
        path + "/actions",
        json={
            "action": "status",
            "conversation_id": req["conversation_id"],
            "version": final["version"],
        },
    )
    assert wrong.status_code == 409
    held = c.get(path, params={"conversation_id": req["conversation_id"]}).json()
    assert held["state"] == "air_cancelled" and held["cancellation"] == final["cancellation"]
    assert (
        c.post(
            path + "/actions",
            json={
                "action": "calendar_preview",
                "conversation_id": req["conversation_id"],
                "version": held["version"],
            },
        ).status_code
        == 409
    )
    assert f.cancels == 1 and f.refund_posts == 1


def test_a_foreign_refund_on_the_original_charge_cannot_trigger_another_refund(ticket):
    c, path, f, req, _ = ticket
    f.lag = True
    pending = cancel(c, path, req).json()
    assert pending["state"] == "air_cancel_pending"
    # The final airline amount was not received. Even if the processor already
    # refunded this original charge separately, the buyer cannot be credited twice.
    f.booking_status = "CANCELLED_WITH_CHARGES"
    f.submitted_refund = {
        "id": "re_external",
        "object": "refund",
        "status": "succeeded",
        "amount": 10025,
        "metadata": {"alice_cancellation": "another-case"},
    }
    current = check(c, path, req)
    assert (
        current["cancellation"]["stage"] == "awaiting_final_terms"
        and "card_refunded_minor" not in current["cancellation"]
    )
    assert f.cancels == 1 and f.refund_posts == 0


@pytest.mark.parametrize(
    "edit", ["untouched", "before_cancellation", "after_preview", "already_removed"]
)
def test_calendar_cleanup_only_touches_reviewed_original_unmodified_events(ticket, edit):
    from desk.schemas import EventAction, EventInput, CreateEvents

    c, path, _, req, _ = ticket
    store = c.app.state.runtime.store

    def action(name, version):
        response = c.post(
            path + "/actions",
            json={"conversation_id": req["conversation_id"], "action": name, "version": version},
        )
        assert response.is_success, response.text
        return response.json()

    review = action("calendar_preview", req["version"])
    calendar = action("calendar_save", review["version"])
    event_id = calendar["itinerary_calendar"]["directions"][0]["ref"].split(":")[1]
    with store.connection() as db:
        original = store.event(db, event_id)
    fields = {k: v for k, v in original.items() if k in EventInput.model_fields}
    unrelated = store.create(
        CreateEvents(event=EventInput.model_validate(fields)), "unrelated-same-time"
    )["event_ids"][0]

    def change_local():
        item = EventInput.model_validate({**fields, "title": "My own changed appointment"})
        store.event_action(
            event_id,
            EventAction(action="update", expected_version=1, scope="series", event=item),
            "edit-saved-trip",
        )

    if edit == "before_cancellation":
        change_local()
    if edit == "already_removed":
        store.event_action(
            event_id,
            EventAction(action="delete", expected_version=1, scope="series"),
            "remove-saved-trip",
        )
    renewed = action("refund_quote", calendar["version"])
    req["version"] = renewed["version"]
    cancelled = cancel(c, path, req).json()
    overview = cancelled["calendar_cleanup"]
    with store.connection() as db:
        assert store.event(db, unrelated)["version"] == 1
    if edit in {"before_cancellation", "already_removed"}:
        assert overview["token"] is None and overview["directions"] == []
        assert overview["kept" if edit == "before_cancellation" else "removed"] == 1
        return
    assert len(overview["directions"]) == 1 and overview["token"]
    decision = {
        "conversation_id": req["conversation_id"],
        "version": cancelled["version"],
        "token": overview["token"],
    }
    if edit == "after_preview":
        change_local()
    removed = c.post(path + "/cancelled-calendar", json=decision)
    if edit == "after_preview":
        assert removed.status_code == 409
        with store.connection() as db:
            assert store.event(db, event_id)["title"] == "My own changed appointment"
    else:
        assert removed.is_success, removed.text
        assert removed.json()["calendar_cleanup"]["removed"] == 1
        assert (
            c.post(path + "/cancelled-calendar", json=decision).json()["calendar_cleanup"][
                "removed"
            ]
            == 1
        )
        with store.connection() as db:
            assert (
                db.execute("SELECT deleted FROM events WHERE id=?", (event_id,)).fetchone()[0] == 1
            )
            assert store.event(db, unrelated)["title"] == original["title"]


@pytest.mark.parametrize("lost", ["airline", "card", "pending", "voucher", "destination"])
def test_uncertain_aftercare_never_cancels_again_or_converts_a_voucher_to_cash(ticket, lost):
    c, path, f, req, _ = ticket
    if lost == "airline":
        f.drop_air = True
    if lost == "card":
        f.drop_stripe = True
    if lost == "pending":
        f.lag = True
    if lost == "voucher":
        f.destination = "voucher"
    if lost == "destination":
        f.destination = "unknown"
    if lost in {"voucher", "destination"}:
        req["version"] = cancel(c, path, req).json()["version"]
    view = cancel(c, path, req).json()
    if lost == "pending":
        assert view["state"] == "air_cancel_pending" and not view["cancellation"].get(
            "card_refunded_minor"
        )
        f.booking_status = f.outcome
    state = check(c, path, req)["cancellation"]
    if lost == "card":
        assert state["stage"] == "refunded" and state["card_refunded_minor"] == 10025
    elif lost in {"airline", "pending"}:
        assert state["stage"] == "awaiting_final_terms" and "card_refunded_minor" not in state
    elif lost == "voucher":
        assert state["stage"] == "voucher"
    else:
        assert state["stage"] == "settlement_to_verify"
    assert (
        cancel(c, path, req).is_success and f.cancels == 1 and f.refund_posts == int(lost == "card")
    )
