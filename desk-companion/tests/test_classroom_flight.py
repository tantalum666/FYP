"""The traveller payment, once-only approval, and issued test ticket must agree."""

from contextlib import contextmanager
import json
from urllib.parse import parse_qs

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import create_app
from desk.flight_booking.agency_card import AgencyTestCard
from desk.flight_booking.market_search import nuitee_test_requested
from desk.flight_booking.nuitee_sandbox import PASSENGER
from session_protocol_fixture import install_session_protocol
from test_nuitee_card import NOW, QUERY, Supplier


class AgencyAir(Supplier):
    def __init__(self):
        super().__init__()
        self.issued, self.lose_booking_reply = True, False
        self.checks, self.change_on_check = 0, None

    def handle(self, req):
        path = req.url.path
        if "/prebooks" in path:
            if req.method == "POST":
                payload = json.loads(req.content)
                assert payload["usePaymentSdk"] is False and payload["passengers"] == [PASSENGER]
                self.prebooks += 1
            else:
                self.checks += 1
                if self.checks == self.change_on_check:
                    self.kg = 0
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "prebookId": "original",
                            "searchId": "testsearch",
                            "price": self.price,
                            "currency": "HKD",
                            "paymentTypes": ["ACC_CREDIT_CARD"],
                            "booking": {
                                "journey": self.raw(),
                                "order": {"reference": {"orderId": "orderref"}},
                            },
                        }
                    ]
                },
            )
        if path.endswith("/bookings/"):
            body = json.loads(req.content)
            assert body == {"prebookId": "original", "payment": {"method": "ACC_CREDIT_CARD"}}
            self.orders.append(body["prebookId"])
            if self.lose_booking_reply:
                self.lose_booking_reply = False
                return httpx.Response(503)
            return httpx.Response(200, json={"data": [{"booking": {"bookingId": "testbooking"}}]})
        if path.endswith("/bookings/testbooking"):
            self.ticketed = self.issued
            book = super().handle(req).json()["data"][0]["booking"]
            book["passengers"] = [{**PASSENGER, "firstName": "JOHN"}]
            return httpx.Response(200, json={"data": [{"booking": book}]})
        return super().handle(req)


class Merchant:
    def __init__(self):
        self.pi = None
        self.writes = []
        self.decline = self.lose_capture_reply = self.livemode = False

    def config(self):
        return {"stripe_account": "acct_fixture"}, {"test_secret_key": "rkcs_test_fixture"}

    @contextmanager
    def stripe(self):
        with httpx.Client(
            base_url="https://api.stripe.com/v1/", transport=httpx.MockTransport(self.handle)
        ) as c:
            yield c, "acct_fixture"

    def handle(self, req):
        path = req.url.path.split("/v1/")[1]
        if req.method == "POST":
            key = req.headers["Idempotency-Key"]
            data = parse_qs(req.content.decode())
            self.writes.append((path, key))
            if path == "payment_intents":
                assert "payment_method" not in data and data["capture_method"] == ["manual"]
                self.pi = {
                    "id": "pi_original",
                    "object": "payment_intent",
                    "livemode": self.livemode,
                    "status": "requires_payment_method",
                    "amount": int(data["amount"][0]),
                    "currency": data["currency"][0],
                    "metadata": {"alice_review": data["metadata[alice_review]"][0]},
                    "capture_method": "manual",
                }
            elif path.endswith("/confirm"):
                assert data["payment_method"] == ["pm_card_visa"]
                if self.decline:
                    return httpx.Response(402)
                self.pi.update(
                    status="requires_capture",
                    amount_capturable=self.pi["amount"],
                    latest_charge="ch_original",
                )
            elif path.endswith("/capture"):
                assert int(data["amount_to_capture"][0]) == self.pi["amount"]
                self.pi.update(status="succeeded", amount_received=self.pi["amount"])
                if self.lose_capture_reply:
                    self.lose_capture_reply = False
                    return httpx.Response(503)
            elif path.endswith("/cancel"):
                self.pi.update(status="canceled", amount_capturable=0)
            else:
                raise AssertionError(path)
        elif path == "charges/ch_original":
            captured = self.pi["status"] == "succeeded"
            return httpx.Response(
                200,
                json={
                    "id": "ch_original",
                    "payment_intent": "pi_original",
                    "livemode": self.livemode,
                    "paid": True,
                    "amount": self.pi["amount"],
                    "currency": self.pi["currency"],
                    "amount_refunded": 0,
                    "captured": captured,
                    "amount_captured": self.pi["amount"] if captured else 0,
                    "payment_method_details": {"card": {"last4": "4242"}},
                },
            )
        else:
            assert path == "payment_intents/pi_original"
        return httpx.Response(200, json=self.pi)


@pytest.fixture
def agency(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_CLASSROOM_COMMERCE", "1")
    monkeypatch.setenv("DESK_LETSFG_SANDBOX_ENABLED", "1")
    air, merchant = AgencyAir(), Merchant()

    def connect():
        app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: NOW)
        checkout = app.state.runtime.live_flight_checkouts
        checkout.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
        checkout.nuitee.transport = httpx.MockTransport(air.handle)
        checkout.agency_card = AgencyTestCard(merchant)
        client = TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
        return client, app.state.runtime

    c, runtime = connect()
    c.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    model = install_session_protocol(runtime)
    model.next_calls = [("live_flight_search", QUERY)]
    res = c.post(
        "/api/assistant/messages",
        headers={"X-Operation-Id": "ordinary-classroom-request"},
        json={
            "message": "帮我订四月十九日香港飞北京首都的票，一个人，十五公斤托运。",
            "language": "zh",
        },
    )
    res.raise_for_status()
    chat, view = res.json()["conversation_id"], res.json()["live_flight_checkout"]
    assert view["settlement"] == "agency_sandbox" and not merchant.writes
    path = "/api/assistant/flight-checkouts/" + view["id"]
    review = c.post(
        path + "/actions",
        json={"conversation_id": chat, "version": view["version"], "action": "select", "number": 1},
    ).json()
    approval = {
        "conversation_id": chat,
        "version": review["version"],
        "currency": "HKD",
        "amount_minor": 120000,
        "confirm_purchase": True,
    }
    return c, path, approval, air, merchant, connect


def status(c, path, approval, version=1):
    r = c.post(
        path + "/actions",
        json={
            "conversation_id": approval["conversation_id"],
            "version": version,
            "action": "status",
        },
    )
    r.raise_for_status()
    return r.json()


def test_one_approval_reopens_both_original_receipts_after_restart(agency):
    c, path, approval, air, merchant, connect = agency
    assert c.post(path + "/test-card", json=approval).status_code == 409
    assert (
        c.post(path + "/agency-test-purchase", json={**approval, "amount_minor": 1}).status_code
        == 409
    )
    assert not merchant.writes and not air.orders
    view = c.post(path + "/agency-test-purchase", json=approval).json()
    assert view["state"] == "completed", view
    assert view["receipt"] == {
        "currency": "HKD",
        "processor_status": "succeeded",
        "charged_minor": 120000,
        "pnr": "ABC123",
        "ticket_numbers": ["9990000000001"],
    }
    replay = c.post(path + "/agency-test-purchase", json=approval).json()
    restarted, _ = connect()
    restarted.cookies.update(c.cookies)
    assert status(restarted, path, approval)["receipt"] == replay["receipt"] == view["receipt"]
    assert len(merchant.writes) == 3 and air.orders == ["original"]
    outsider, _ = connect()
    assert outsider.post(path + "/agency-test-purchase", json=approval).status_code in (401, 403)
    assert (
        restarted.post(
            path + "/agency-test-purchase", json={**approval, "conversation_id": "unrelated"}
        ).status_code
        == 404
    )


@pytest.mark.parametrize("loss", ["book", "capture", "ticket"])
def test_lost_reply_or_delayed_issuance_recovers_original(agency, loss):
    c, path, approval, air, merchant, _ = agency
    air.lose_booking_reply = loss == "book"
    merchant.lose_capture_reply = loss == "capture"
    air.issued = loss != "ticket"
    first = c.post(path + "/agency-test-purchase", json=approval).json()
    assert first["state"] in {"uncertain", "processing", "ticketed_payment_pending"}
    assert "charged_minor" not in first["receipt"]
    if loss == "ticket":
        assert not any(p.endswith("/capture") for p, _ in merchant.writes)
    air.issued = True
    assert status(c, path, approval)["state"] == "completed"
    assert len(merchant.writes) == 3 and set(air.orders) == {"original"} and air.prebooks == 1


def test_decline_releases_original_without_booking(agency):
    c, path, approval, air, merchant, _ = agency
    merchant.decline = True
    c.post(path + "/agency-test-purchase", json=approval).raise_for_status()
    assert status(c, path, approval)["state"] == "failed"
    assert merchant.pi["status"] == "canceled" and not air.orders


def test_baggage_change_after_authorization_releases_hold(agency):
    c, path, approval, air, merchant, _ = agency
    air.change_on_check = 2
    c.post(path + "/agency-test-purchase", json=approval).raise_for_status()
    assert status(c, path, approval)["state"] == "failed"
    assert merchant.pi["status"] == "canceled" and not air.orders


def test_live_object_cannot_proceed_to_confirmation(agency):
    c, path, approval, air, merchant, _ = agency
    merchant.livemode = True
    view = c.post(path + "/agency-test-purchase", json=approval).json()
    assert view["state"] == "uncertain"
    assert [p for p, _ in merchant.writes] == ["payment_intents"] and not air.orders


def test_mismatched_reread_is_historical_and_never_recharges(agency):
    c, path, approval, _, merchant, _ = agency
    assert c.post(path + "/agency-test-purchase", json=approval).json()["state"] == "completed"
    merchant.pi["currency"] = "usd"
    stale = status(c, path, approval)
    assert stale["state"] != "completed" and stale["receipt"]["last_verified"] is True
    assert len(merchant.writes) == 3


def test_daily_desk_requires_an_explicit_classroom_flight():
    assert nuitee_test_requested("用课堂沙盒帮我订香港飞东京的机票", None, classroom=True)
    assert not nuitee_test_requested("帮我买张香港飞东京的机票", None, classroom=True)
    assert not nuitee_test_requested("真实机票，不用课堂沙盒", None, classroom=True)
    assert not nuitee_test_requested("用 LetsFG 课堂沙盒订机票", None, classroom=True)
    assert not nuitee_test_requested("Nuitée 测试航班", None, classroom=True)
