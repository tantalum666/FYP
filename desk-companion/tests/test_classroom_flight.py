"""The traveller payment, once-only approval, and issued test ticket must agree."""

from contextlib import contextmanager
from datetime import timedelta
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
        self.people = [dict(PASSENGER)]
        self.issued_tickets = None
        self.amend_receipt = None
        self.refund_previews = 0
        self.refund_pnr = "ORDERREF"

    def raw(self):
        result = super().raw()
        result["passengers"] = {"adults": len(self.people)}
        return result

    def handle(self, req):
        path = req.url.path
        if path.endswith("/bookings/testbooking/cancellations"):
            assert req.method == "GET"
            self.refund_previews += 1
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "pnr": self.refund_pnr,
                            "confidence": "confirmed",
                            "timestamp": NOW.isoformat(),
                            "expiresAt": (NOW + timedelta(minutes=10)).isoformat(),
                            "refund": {"display": {"amount": 150.25, "currency": "HKD"}},
                            "penalty": {"display": {"amount": 1049.75, "currency": "HKD"}},
                        }
                    ]
                },
            )
        if "/prebooks" in path:
            if req.method == "POST":
                payload = json.loads(req.content)
                assert payload["usePaymentSdk"] is False and payload["passengers"] == self.people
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
                                "passengers": self.people,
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
            book["passengers"] = [{**p, "firstName": p["firstName"].upper()} for p in self.people]
            if self.amend_receipt:
                self.amend_receipt(book)
            if self.issued_tickets is not None:
                book["ticketData"]["tickets"] = self.issued_tickets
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
    monkeypatch.setenv("DESK_TRAVEL_SUPPLIER", "letsfg")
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


@pytest.mark.parametrize("switch_tool", ["flight_purchase_review", "live_flight_search", "typed"])
def test_spoken_first_choice_can_continue_into_the_separate_test_checkout(agency, switch_tool):
    import asyncio

    from desk.app import COOKIE
    from desk.openai_live import OPENAI_LIVE_ENDPOINT
    from desk.voice import VoiceConfig
    from test_market_flight_conversation import MarketLane, send
    from voice_fixtures import Provider, Socket

    _, _, _, air, merchant, connect = agency
    client, runtime = connect()
    runtime.live_flight_checkouts.classroom = False
    live = MarketLane(runtime)
    live.price["PEK"] = 800
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    owner = {"kind": "owner", "id": "owner", "session": client.cookies[COOKIE]}
    model = install_session_protocol(runtime)
    model.next_calls = [("live_flight_search", {**QUERY, "checked_bag_kg": 20})]
    first = send(client, "帮我查真实航班", "live-offers")
    chat_id = first["conversation_id"]
    live_card = first["live_flight_checkout"]
    assert live_card["provider"] == "letsfg" and live_card["state"] == "offers"
    service = runtime.voice
    service.config = VoiceConfig("openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fixture", "marin")

    async def spoken(words, tool, arguments=None):
        class Live(Provider):
            async def send(self, raw):
                item = json.loads(raw)
                if item["type"] == "session.start":
                    self.queue.put_nowait({"type": "session.started"})
                elif item["type"] == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 1}})

        provider = Live()

        def speak():
            provider.queue.put_nowait({
                "type": "session.input_transcript.delta", "delta": words,
                "start_ms": 100, "end_ms": 1300,
            })
            for item in (
                {"type": "response.created", "response": {"id": "resp_flight"}},
                {"type": "response.function_call_arguments.done", "name": tool,
                 "arguments": json.dumps(arguments or {}), "call_id": "call_flight",
                 "response_id": "resp_flight"},
                {"type": "response.completed", "response": {"id": "resp_flight",
                    "status": "completed", "usage": {"input_tokens": 1, "output_tokens": 1}}},
            ):
                provider.queue.put_nowait({"type": "response.event", "delegation_id": "delegation", "event": item})

        class Browser(Socket):
            async def send_json(self, item):
                await super().send_json(item)
                if item["type"] == "flight_checkout":
                    self.queue.put_nowait({"type": "stop"})

        websocket = Browser(when_ready=speak)
        service.connector = lambda *args, **kwargs: provider
        principal = service.consume(service.ticket(owner)["ticket"])
        await asyncio.wait_for(service.run(websocket, principal, "zh", conversation_id=chat_id), timeout=6)
        shown = [item for item in websocket.messages if item["type"] == "flight_checkout"]
        assert len(shown) == 1, websocket.messages
        return shown[0]["live_flight_checkout"]

    chosen = asyncio.run(spoken("呃选第一个吧", "flight_purchase_review"))
    assert chosen["id"] == live_card["id"] and chosen["selected"] == 1
    assert chosen["state"] == "seller_only" and chosen["reason"] == "checked_baggage_unverified"
    words = "帮我用测试卡购买这个航班"
    if switch_tool == "typed":
        sandbox = send(client, words, "explicit-test-switch", chat_id)["live_flight_checkout"]
    else:
        sandbox = asyncio.run(spoken(words, switch_tool, {**QUERY, "destination": ["NRT"], "checked_bag_kg": 0}
                                    if switch_tool == "live_flight_search" else None))
    assert sandbox["id"] != chosen["id"] and sandbox["provider"] == "nuitee_sandbox"
    assert sandbox["settlement"] == "agency_sandbox" and sandbox["state"] == "offers"
    assert sandbox["market"] == live_card["market"] and len(live.searches) == 1
    selected = asyncio.run(spoken("买第一班", "flight_purchase_review"))
    assert selected["id"] == sandbox["id"] and selected["state"] == "review"
    assert selected["choices"][0]["checked_bag_kg"] == 23 and not merchant.writes and not air.orders
    purchase = client.post(
        f"/api/assistant/flight-checkouts/{selected['id']}/agency-test-purchase",
        json={"conversation_id": chat_id, "version": selected["version"], "currency": "HKD",
              "amount_minor": selected["choices"][0]["total_minor"], "confirm_purchase": True},
    )
    purchase.raise_for_status()
    result = purchase.json()
    assert result["state"] == "completed" and result["receipt"]["charged_minor"] == 120000
    assert len(result["receipt"]["ticket_numbers"]) == 1 and len(air.orders) == 1
    assert [path.rsplit("/", 1)[-1] for path, _ in merchant.writes] == ["payment_intents", "confirm", "capture"]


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


def test_expired_test_account_stops_before_prebook_and_does_not_start_recovery(agency, monkeypatch):
    from desk.store import DomainError

    client, path, approval, air, merchant, _ = agency
    def expired():
        raise DomainError("SHOP_TEST_ENROLMENT_EXPIRED", 503)

    monkeypatch.setattr(merchant, "stripe", expired)
    failed = client.post(path + "/agency-test-purchase", json=approval, headers={"Prefer": "respond-async"})
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "SHOP_TEST_ENROLMENT_EXPIRED"
    row = client.get(path, params={"conversation_id": approval["conversation_id"]}).json()
    assert row["state"] == "review" and row["version"] == approval["version"]
    assert not merchant.writes and not air.orders and not air.prebooks


@pytest.mark.parametrize("reason", ["deadline", "expired_key", "missing_config"])
def test_rejected_merchant_stops_advertising_an_untouched_review(agency, monkeypatch, reason):
    from desk.flight_booking.live_chat import describe
    from desk.store import DomainError

    client, path, approval, air, merchant, _ = agency
    lane = client.app.state.runtime.live_flight_checkouts
    assert lane.test_purchase_available
    if reason == "deadline":
        lane.test_merchant_expires = NOW.date()
    elif reason == "missing_config":
        def missing():
            raise DomainError("SHOP_TEST_CONFIG", 503)

        monkeypatch.setattr(merchant, "config", missing)
    else:
        def reject():
            raise DomainError("SHOP_TEST_ENROLMENT_EXPIRED", 503)

        monkeypatch.setattr(merchant, "stripe", reject)
        failed = client.post(path + "/agency-test-purchase", json=approval)
        assert failed.status_code == 503
    assert not client.get("/api/workspace").json().get("test_purchases", {}).get("flights")
    row = client.get(path, params={"conversation_id": approval["conversation_id"]}).raise_for_status().json()
    assert row["state"] == "review" and row["payment_unavailable"] is True
    assert not row["choices"][row["selected"] - 1]["payable"]
    assert "没有订票" in describe(row, True)
    assert "Nothing was booked" in describe(row, False)
    assert client.post(path + "/agency-test-purchase", json=approval).status_code in (409, 503)
    assert not air.orders and not air.prebooks and not merchant.writes
    if reason == "expired_key":
        monkeypatch.setattr(merchant, "config", lambda: (
            {"stripe_account": "acct_fixture"}, {"test_secret_key": "rkcs_test_replaced"},
        ))
        assert lane.test_purchase_available and not merchant.writes


def test_temporary_processor_timeout_does_not_permanently_disable_new_test_payments(agency, monkeypatch):
    from desk.store import DomainError

    client, path, approval, air, merchant, _ = agency

    def unavailable():
        raise DomainError("SHOP_PROVIDER_UNAVAILABLE", 503)

    monkeypatch.setattr(merchant, "stripe", unavailable)
    assert client.post(path + "/agency-test-purchase", json=approval).status_code == 503
    assert client.app.state.runtime.live_flight_checkouts.test_purchase_available
    assert not air.orders and not air.prebooks and not merchant.writes


@pytest.mark.parametrize(("bad", "credentials"), [
    (None, None), ([], None), ({"stripe_keys_path": None}, None),
    ({"stripe_account": 3, "review_key": "r" * 36}, None),
    ({"stripe_account": "acct_example", "review_key": None}, None),
    ({"stripe_account": "acct_example", "review_key": "r" * 36}, []),
    ({"stripe_account": "acct_example", "review_key": "r" * 36},
     {"test_publishable_key": "pk_test_" + "f" * 12, "test_secret_key": 123}),
])
def test_malformed_new_test_profile_cannot_block_the_ordinary_workspace(tmp_path, monkeypatch, bad, credentials):
    path = tmp_path / "payment.json"
    if isinstance(bad, dict) and "stripe_keys_path" not in bad:
        keys = tmp_path / "keys.json"
        if credentials is None:
            credentials = {"test_publishable_key": "pk_test_" + "f" * 12,
                           "test_secret_key": "rk_test_" + "m" * 12}
        keys.write_text(json.dumps(credentials))
        keys.chmod(0o600)
        bad = {**bad, "stripe_keys_path": str(keys)}
    path.write_text(json.dumps(bad))
    path.chmod(0o600)
    monkeypatch.setenv("DESK_FLIGHT_TEST_MERCHANT_CONFIG", str(path))
    app = create_app(tmp_path / "db", password="fixture", scheduler=False, connector_configs=())
    app.state.runtime.live_flight_checkouts.nuitee.keys = {"private": "sand_" + "s" * 22}
    with TestClient(app, headers={"X-Desk-Request": "1"}, raise_server_exceptions=False) as c:
        c.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
        result = c.get("/api/workspace").raise_for_status().json()
        assert result["test_purchases"]["flights"] is False


def test_flight_only_enrolment_preserves_old_store_and_payment_identity(tmp_path, monkeypatch):
    from desk.store import DomainError

    def enrolled(name):
        keys = tmp_path / (name + "-keys.json")
        keys.write_text(json.dumps({"test_publishable_key": "pk_test_" + name, "test_secret_key": "rk_test_" + name}))
        path = tmp_path / (name + ".json")
        path.write_text(json.dumps({
            "stripe_account": "acct_" + name, "review_key": name * 24, "stripe_keys_path": str(keys),
        }))
        for file in (path, keys):
            file.chmod(0o600)
        return str(path)

    monkeypatch.setenv("DESK_CLASSROOM_MERCHANT_CONFIG", enrolled("archive"))
    monkeypatch.setenv("DESK_FLIGHT_TEST_MERCHANT_CONFIG", enrolled("current"))
    app = create_app(tmp_path / "db", password="fixture", scheduler=False, connector_configs=())
    runtime = app.state.runtime
    lane = runtime.live_flight_checkouts
    assert not runtime.shop_orders.accepts_new_baskets
    assert runtime.shop_orders.classroom_provider.config()[0]["stripe_account"] == "acct_archive"
    assert lane.agency_card.account() == "acct_current"
    seen = []

    def read_only(card, session, offer):
        assert card.account() == session["merchant"]
        seen.append(card.account())
        return {"original": True}

    monkeypatch.setattr(AgencyTestCard, "read", read_only)
    for account in ("acct_archive", "acct_current"):
        assert lane.read_original_payment({"merchant": account}, {})["original"]
    with pytest.raises(DomainError):
        lane.read_original_payment({"merchant": "acct_other"}, {})
    assert seen == ["acct_archive", "acct_current"]
    # Losing current credentials must not silently use the old shop to make a new sale.
    (tmp_path / "current-keys.json").unlink()
    lane.nuitee.keys = {"private": "sand_" + "a" * 22}
    assert not lane.test_purchase_available
    assert lane.read_original_payment({"merchant": "acct_archive"}, {})["original"]
    assert seen[-1] == "acct_archive"


def test_review_on_rotated_merchant_requires_a_new_decision(agency, monkeypatch):
    client, path, approval, air, merchant, _ = agency
    monkeypatch.setattr(merchant, "config", lambda: (
        {"stripe_account": "acct_rotated"}, {"test_secret_key": "rkcs_test_rotated"},
    ))
    result = client.post(path + "/agency-test-purchase", json=approval).json()
    assert result["reason"] == "test_merchant_changed" and result["state"] == "review"
    assert result["version"] > approval["version"]
    again = client.post(path + "/agency-test-purchase", json=approval).json()
    assert again["version"] == result["version"]
    assert not merchant.writes and not air.orders and not air.prebooks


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
    assert view["state"] == "needs_attention"
    assert [p for p, _ in merchant.writes] == ["payment_intents"] and not air.orders


def test_mismatched_reread_is_historical_and_never_recharges(agency):
    c, path, approval, _, merchant, _ = agency
    assert c.post(path + "/agency-test-purchase", json=approval).json()["state"] == "completed"
    merchant.pi["currency"] = "usd"
    stale = status(c, path, approval)
    assert stale["state"] != "completed" and stale["receipt"]["last_verified"] is True
    assert len(merchant.writes) == 3


def test_daily_desk_requires_an_explicit_classroom_flight():
    from types import SimpleNamespace
    ongoing = SimpleNamespace(items=[{"role":"user","text":"用课堂沙盒帮我买香港去东京的机票"},
                                     {"role":"assistant","text":"羽田机场（HND）还是成田机场（NRT）？"}])
    assert nuitee_test_requested("两个机场都可以。", ongoing, classroom=True)
    assert nuitee_test_requested("Both airports are fine", ongoing, classroom=True)
    assert not nuitee_test_requested("另外帮我买去北京的机票，两个机场都行", ongoing, classroom=True)
    assert not nuitee_test_requested("这次我要真实机票，两个机场都行", ongoing, classroom=True)
    assert nuitee_test_requested("用课堂沙盒帮我订香港飞东京的机票", None, classroom=True)
    assert not nuitee_test_requested("帮我买张香港飞东京的机票", None, classroom=True)
    assert not nuitee_test_requested("真实机票，不用课堂沙盒", None, classroom=True)
    assert not nuitee_test_requested("用 LetsFG 课堂沙盒订机票", None, classroom=True)
    assert not nuitee_test_requested("Nuitée 测试航班", None, classroom=True)


def test_rehearsal_from_previous_turn_reaches_nuitee_for_text_and_voice(agency):
    from desk import voice_commerce
    from desk.app import COOKIE

    client, _, _, air, merchant, _ = agency
    runtime = client.app.state.runtime
    runtime.letsfg_enabled = False
    runtime.live_flight_checkouts.classroom = False
    api = install_session_protocol(runtime)
    request = {**QUERY, "environment": "sandbox"}
    intro = client.post(
        "/api/assistant/messages", headers={"X-Operation-Id": "rehearsal"},
        json={"message": "行李也要算进去，想演练一下买机票的流程。", "language": "zh"},
    ).json()
    api.next_calls = [("live_flight_search", request)]
    words = "我从香港走，去北京首都，四月十九日，一人十五公斤行李。"
    reply = client.post(
        "/api/assistant/messages", headers={"X-Operation-Id": "rehearsal-dates"},
        json={"message": words, "conversation_id": intro["conversation_id"], "language": "zh"},
    ).json()
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.entries[reply["conversation_id"]]
    voice, _ = voice_commerce.prepare(
        runtime, owner, chat, "voice/rehearsal", {"market_flight_request": request}, words, "zh"
    )
    for result in (reply, voice):
        card = result["live_flight_checkout"]
        assert card["provider"] == "nuitee_sandbox"
        assert "environment" not in card["market"]
    real, _ = voice_commerce.prepare(
        runtime, owner, chat, "voice/live", {"market_flight_request": request},
        "现在换成真实票价，别用测试卡", "zh"
    )
    assert real["live_flight_checkout"]["provider"] == "nuitee_production"
    assert not merchant.writes and not air.orders


def test_daily_purchase_actions_and_voice_keep_the_selected_seller(agency, monkeypatch):
    from desk import voice_commerce
    from desk.app import COOKIE
    from desk.flight_booking.market_search import checkout_seller
    from desk.tool_policy import tool_visible

    client, _, approval, air, merchant, _ = agency
    runtime = client.app.state.runtime
    flights = runtime.live_flight_checkouts
    flights.classroom = False
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.entries[approval["conversation_id"]]
    snapshot = client.get("/api/workspace").json()
    assert not snapshot.get("classroom_commerce") and snapshot["test_purchases"]["flights"]
    tools = voice_commerce.quote_tools(runtime, owner)
    assert tool_visible("live_flight_search", True, classroom_quotes=tools)
    assert not tool_visible("sandbox_shop_quote", True, classroom_quotes=tools)
    assert not voice_commerce.quote_tools(runtime, {"kind": "agent"})
    for words in ("用测试卡买机票", "试买一张机票", "Try a test card for this flight"):
        assert checkout_seller(words, None, enrolled=True) == ("nuitee_sandbox", True)
    for words in ("查真实票价，不用测试卡", "Don't use a test card for my flight"):
        assert checkout_seller(words, None) == ("letsfg", False)
    assert checkout_seller("Nuitée 沙盒航班", None) == ("nuitee_sandbox", False)

    result = client.post("/api/assistant/messages", headers={"X-Operation-Id": "normal-test-search"}, json={
        "message": "比较测试航班", "classroom_query": QUERY, "language": "zh",
    })
    result.raise_for_status()
    assert result.json()["live_flight_checkout"]["settlement"] == "agency_sandbox"
    conflicting = client.post("/api/assistant/messages", headers={"X-Operation-Id": "different-seller"}, json={
        "message": "只查真实机票，不要模拟付款", "classroom_query": QUERY,
    })
    assert conflicting.status_code == 409
    test_card, _ = voice_commerce.prepare(
        runtime, owner, chat, "voice/normal-test", {"market_flight_request": QUERY}, "用测试卡买机票", "zh"
    )
    assert test_card["live_flight_checkout"]["provider"] == "nuitee_sandbox"
    live_card, _ = voice_commerce.prepare(
        runtime, owner, chat, "voice/normal-live", {"market_flight_request": QUERY}, "查真实航班", "zh"
    )
    assert live_card["live_flight_checkout"]["provider"] == "letsfg"
    assert live_card["live_flight_checkout"].get("settlement") != "agency_sandbox"
    assert not merchant.writes and not air.orders
    monkeypatch.setattr(flights, "agency_card", None)
    assert not client.get("/api/workspace").json()["test_purchases"]["flights"]
    denied = client.post("/api/assistant/messages", headers={"X-Operation-Id": "unavailable-test"}, json={
        "message": "比较测试航班", "classroom_query": QUERY,
    })
    assert denied.status_code == 403


def test_closed_page_recovers_the_original_purchase_after_service_restart(agency):
    c, path, approval, air, merchant, connect = agency
    air.lose_booking_reply = True
    first = c.post(path + "/agency-test-purchase", json=approval).json()
    assert first["state"] == "uncertain"
    restarted, runtime = connect()
    restarted.cookies.update(c.cookies)
    runtime.store.clock = lambda: NOW + timedelta(seconds=16)
    with runtime.store.connection(write=True) as db:
        db.execute(
            "UPDATE workspace_preferences SET data=json_set(data, '$.proactivity', 'off') WHERE id=1"
        )
    # No browser status POST or fresh buyer decision occurs here.
    runtime.live_flight_checkouts.follow_one()
    read = restarted.get(path, params={"conversation_id": approval["conversation_id"]}).json()
    assert read["state"] == "completed" and read["receipt"]["charged_minor"] == 120000
    runtime.live_flight_checkouts.follow_one()
    assert air.prebooks == 1 and set(air.orders) == {"original"} and len(merchant.writes) == 3


@pytest.mark.parametrize("gate", ["unapproved", "logout", "privacy_epoch", "hidden"])
def test_background_purchase_requires_the_original_authority(agency, gate):
    from desk.app import COOKIE

    c, path, approval, air, merchant, _ = agency
    runtime = c.app.state.runtime
    if gate != "unapproved":
        air.issued = False
        first = c.post(path + "/agency-test-purchase", json=approval).json()
        assert first["state"] == "processing" and not first["receipt"].get("charged_minor")
    if gate == "logout":
        runtime.store.logout(c.cookies[COOKIE])
    if gate == "privacy_epoch":
        with runtime.store.connection(write=True) as db:
            db.execute("UPDATE personal_settings SET epoch=epoch+1 WHERE id=1")
    if gate == "hidden":
        with runtime.store.connection(write=True) as db:
            db.execute(
                "UPDATE settings SET data=json_set(data,'$.hide_private',json('true')),version=version+1 WHERE id=1"
            )
    runtime.store.clock = lambda: NOW + timedelta(seconds=16)
    air.issued = True
    before = len(merchant.writes)
    runtime.live_flight_checkouts.follow_one()
    assert len(merchant.writes) == before
    assert not any(op.endswith("/capture") for op, _ in merchant.writes)


def test_refund_preview_is_bound_to_the_original_supplier_order_and_never_cancels(agency):
    c, path, approval, air, merchant, _ = agency
    paid = c.post(path + "/agency-test-purchase", json=approval).json()
    req = {
        "conversation_id": approval["conversation_id"],
        "version": paid["version"],
        "action": "refund_quote",
    }
    quote = c.post(path + "/actions", json=req).json()
    assert quote["state"] == "completed" and quote["refund_estimate"]["refund_minor"] == 15025
    assert quote["refund_estimate"]["penalty_minor"] == 104975
    assert quote["receipt"] == paid["receipt"] and len(merchant.writes) == 3
    message = c.post(
        "/api/assistant/messages",
        headers={"X-Operation-Id": "original-refund-query"},
        json={
            "message": "刚才那张机票能退多少？",
            "language": "zh",
            "conversation_id": approval["conversation_id"],
        },
    )
    message.raise_for_status()
    assert (
        "150.25" in message.json()["message"] and air.refund_previews == 2 and len(air.orders) == 1
    )
    air.refund_pnr = "WRONG"
    refused = c.post(path + "/actions", json={**req, "version": quote["version"]})
    assert refused.status_code == 502 and len(merchant.writes) == 3


def test_classroom_voice_prepares_private_review_without_financial_authority(agency):
    from desk.app import COOKIE
    from desk import voice_commerce
    from desk.tool_policy import CLASSROOM_VOICE_QUOTES, tool_visible

    c, _, approval, air, merchant, _ = agency
    runtime = c.app.state.runtime
    who = {"kind": "owner", "session": c.cookies[COOKIE]}
    chat = runtime.voice.conversations.entries[approval["conversation_id"]]
    shown, spoken = voice_commerce.prepare(
        runtime, who, chat, "voice/one", {"market_flight_request": QUERY}, "查一张测试机票", "zh"
    )
    assert (
        shown["type"] == "flight_checkout"
        and shown["live_flight_checkout"]["settlement"] == "agency_sandbox"
    )
    assert set(spoken) == {"review_ready", "spoken_summary", "state", "saved"}
    assert not merchant.writes and not air.orders
    for name in CLASSROOM_VOICE_QUOTES:
        assert not tool_visible(name, True, channel="voice")
        assert not tool_visible(name, False, channel="voice", classroom_quotes=True)
        assert tool_visible(name, True, channel="voice", classroom_quotes=True)
    assert not voice_commerce.available(runtime, {"kind": "agent"})
    runtime.store.logout(who["session"])
    assert not voice_commerce.available(runtime, who)


def test_async_confirmation_returns_approval_before_fulfilment(agency):
    c, path, approval, air, merchant, _ = agency
    response = c.post(
        path + "/agency-test-purchase", headers={"Prefer": "respond-async"}, json=approval
    )
    assert response.status_code == 202 and response.headers["preference-applied"] == "respond-async"
    assert response.json()["state"] == "processing" and not response.json()["receipt"]
    # The test client drains post-response tasks. A GET observes the original purchase.
    current = c.get(path, params={"conversation_id": approval["conversation_id"]}).json()
    assert current["state"] == "completed" and current["receipt"]["charged_minor"] == 120000
    assert air.orders == ["original"] and len(merchant.writes) == 3

@pytest.mark.parametrize("problem", ["none", "partial", "repeated_number", "wrong_person"])
def test_two_adults_receive_two_matching_tickets_before_one_capture(agency, problem):
    client, _, _, airline, merchant, _ = agency
    jane = {
        **PASSENGER, "firstName": "Jane", "lastName": "Roe", "middleName": "Marie",
        "birthday": "1995-07-12", "gender": "F", "documentNumber": "987654321",
    }
    airline.people = [dict(PASSENGER), jane]
    airline.price = 2140.03
    first = {**PASSENGER, "passengerIndex": 0, "status": "issued", "ticketNumber": "9990000000001"}
    second = {**jane, "passengerIndex": 1, "status": "issued", "ticketNumber": "9990000000002"}
    airline.issued_tickets = {
        "none": [second, first], "partial": [first],
        "repeated_number": [first, {**second, "ticketNumber": first["ticketNumber"]}],
        "wrong_person": [first, {**second, "documentNumber": PASSENGER["documentNumber"]}],
    }[problem]
    reply = client.post("/api/assistant/messages", headers={"X-Operation-Id": "two-adults"},
                        json={"message": "查询两位成人的票价", "language": "zh",
                              "classroom_query": {**QUERY, "adults": 2}}).json()
    chat, row = reply["conversation_id"], reply["live_flight_checkout"]
    option = row["choices"][0]
    assert (option["passenger_count"], option["checked_bags"], option["total_minor"]) == (2, 2, 214003)
    path = "/api/assistant/flight-checkouts/" + row["id"]
    reviewed = client.post(path + "/actions", json={"conversation_id": chat, "version": row["version"],
                                                    "action": "select", "number": 1}).json()
    assert reviewed["test_travellers"] == ["John Doe", "Jane Roe"]
    assert not merchant.writes
    approval = {"conversation_id": chat, "version": reviewed["version"], "currency": "HKD",
                "amount_minor": 214003, "confirm_purchase": True}
    result = client.post(path + "/agency-test-purchase", json=approval).json()
    captures = [k for p, k in merchant.writes if p.endswith("/capture")]
    if problem == "none":
        assert result["state"] == "completed" and len(captures) == 1
        assert result["receipt"]["ticket_holders"] == [
            {"name": "John Doe", "ticket_number": first["ticketNumber"]},
            {"name": "Jane Roe", "ticket_number": second["ticketNumber"]},
        ]
    else:
        assert not captures and result["state"] in {"processing", "needs_attention"}
        assert not result["receipt"].get("charged_minor")


@pytest.mark.parametrize("deletion", ["occurrence", "series"])
def test_original_issued_ticket_saves_a_private_event_only_after_current_calendar_review(agency, deletion):
    from desk.schemas import CreateEvents, EventAction, EventInput

    client, path, purchase, airline, merchant, _ = agency
    paid = client.post(path + "/agency-test-purchase", json=purchase).json()
    assert paid["state"] == "completed"
    original_dispatch = (list(airline.orders), list(merchant.writes))
    store = client.app.state.runtime.store
    with store.connection() as db:
        initial_count = db.execute("SELECT count(*) FROM events WHERE deleted=0").fetchone()[0]

    def action(name, version):
        return client.post(path + "/actions", json={"conversation_id": purchase["conversation_id"],
                                                   "version": version, "action": name})
    assert action("calendar_save", paid["version"]).status_code == 409
    first = action("calendar_preview", paid["version"]).json()
    detail = "/api/assistant/purchases/air/" + paid["id"]
    assert "itinerary_calendar" not in client.get(detail).raise_for_status().json()
    direction, = first["itinerary_calendar"]["directions"]
    assert direction["fit"] == "clear" and direction["timezone"] == "Asia/Hong_Kong"
    assert not any(s in str(direction) for s in ("ABC123", "9990000000001", "John", "Doe"))
    conflict = EventInput(title="Existing appointment", **{k: direction[k] for k in ("timezone","start_local","end_local")})
    store.create(CreateEvents(event=conflict), "competing-calendar-event")
    fresh = action("calendar_save", first["version"]).json()
    assert fresh["itinerary_calendar"]["state"] == "preview"
    assert fresh["itinerary_calendar"]["directions"][0]["fit"] == "conflict"
    with store.connection() as db:
        assert db.execute("SELECT count(*) FROM events WHERE deleted=0").fetchone()[0] == initial_count+1
    saved = action("calendar_save",fresh["version"]).json()
    assert saved["itinerary_calendar"]["state"] == "saved"
    assert action("calendar_save",fresh["version"]).json()["itinerary_calendar"] == saved["itinerary_calendar"]
    entry, = saved["itinerary_calendar"]["directions"]
    assert entry["ref"].startswith("calendar:") and entry["status"] == "saved"
    assert client.get(detail).json()["itinerary_calendar"] == saved["itinerary_calendar"]
    ident = entry["ref"].split(":")[1]
    with store.connection() as db:
        row = store.event(db,ident)
        assert (row["visibility"], row["origin"], row["reminder_minutes"]) == ("private","assistant",[])
        assert not any(x in row["title"] for x in ("ABC123","9990000000001","John","Doe"))
        assert db.execute("SELECT count(*) FROM events WHERE deleted=0").fetchone()[0] == initial_count+2
    store.event_action(ident,EventAction(action="delete",expected_version=1,scope=deletion,
                                         occurrence_key=entry["ref"].split(":",2)[2]), "later-remove")
    reopened = action("calendar_save",fresh["version"]).json()
    assert reopened["itinerary_calendar"]["directions"] == [{"direction":"outbound","status":"removed"}]
    assert client.get(detail).json()["itinerary_calendar"] == reopened["itinerary_calendar"]
    assert (airline.orders, merchant.writes) == original_dispatch


def test_spoken_style_calendar_request_uses_only_the_original_issued_booking(agency):
    client, path, purchase, airline, merchant, _ = agency
    confirmed = client.post(path + "/agency-test-purchase",json=purchase).json()
    assert confirmed["state"] == "completed"
    writes = list(merchant.writes)
    def ask(key, words):
        return client.post("/api/assistant/messages",headers={"X-Operation-Id":key},
                           json={"message":words,"language":"zh","conversation_id":purchase["conversation_id"]}).json()
    preview = ask("show-calendar","把刚才买的往返机票加到日历")
    assert preview["live_flight_checkout"]["itinerary_calendar"]["state"] == "preview"
    saved = ask("save-calendar","确认加入日历")
    assert saved["live_flight_checkout"]["itinerary_calendar"]["state"] == "saved"
    assert list(merchant.writes) == writes and len(airline.orders) == 1


@pytest.mark.parametrize("fault", [None, "different_total", "missing_taxes", "wrong_currency", "unconverted"])
def test_converted_supplier_rounding_cannot_change_the_test_card_charge(agency, fault):
    c, path, approval, air, merchant, _ = agency

    def breakdown(b):
        # Same shape as the 6 December HKG–HND sandbox receipt. Both component
        # breakdowns must explain the cent and the passenger-approved fare stays exact.
        card = approval["amount_minor"] / 100
        supplier = card + (0.02 if fault == "different_total" else 0.01)
        parts = {"base": card - 200, "taxes": 200.01, "currency": "HKD", "total": supplier}
        b["payment"] = {"amount": supplier, "currency": "HKD"}
        b["paymentStatus"] = "completed"
        b["order"].update(currency="HKD", price=dict(parts))
        b["journey"]["pricing"] = {"converted": fault != "unconverted", "display": {**parts, "total": card}}
        if fault == "missing_taxes":
            del b["order"]["price"]["taxes"]
        if fault == "wrong_currency":
            b["journey"]["pricing"]["display"]["currency"] = "USD"

    air.amend_receipt = breakdown
    view = c.post(path + "/agency-test-purchase", json=approval).json()
    if fault:
        assert view["state"] == "needs_attention"
        assert "charged_minor" not in view["receipt"]
        assert not any(route.endswith("/capture") for route, _ in merchant.writes)
        air.amend_receipt = None
        view = status(c, path, approval)
    else:
        assert view["receipt"]["supplier_settled_minor"] == approval["amount_minor"] + 1
    assert view["state"] == "completed"
    assert view["receipt"]["charged_minor"] == approval["amount_minor"]
    assert len(view["receipt"]["ticket_numbers"]) == 1 and air.orders == ["original"]


def test_direct_traveller_card_still_requires_the_exact_supplier_payment():
    from desk.flight_booking.nuitee_checkout import _supplier_settlement
    with pytest.raises(ValueError):
        _supplier_settlement({"payment": {"currency": "HKD", "amount": 2425.24}}, {},
                             {"currency": "HKD", "total_minor": 242523})
