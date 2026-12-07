import json

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import COOKIE

from test_market_flight_conversation import send
from test_nuitee_hotel_rates import QUERY, catalogue, rates, start


CHECKOUT = "/api/assistant/hotel-checkouts/"


@pytest.mark.parametrize("legacy", [False, True])
def test_expired_offer_reprices_the_same_hotel_and_keeps_approval_separate(tmp_path, monkeypatch, legacy):
    client, runtime, _ = start(tmp_path, monkeypatch)
    client = TestClient(client.app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    seen = []
    stale = "stale_offer"
    fresh = "fresh_offer"

    def rates_supplier(req):
        if req.method == "GET":
            return catalogue(req)
        terms = json.loads(req.content)
        assert terms["hotelIds"] == ["lp123"]
        assert terms["guestNationality"] == "HK"
        assert terms["checkin"] == QUERY["checkin"] and terms["checkout"] == QUERY["checkout"]
        offer = fresh if seen else stale
        seen.append(("search", offer))
        body = rates(1300 if offer == fresh else 1200).json()
        body["data"][0]["roomTypes"][-1]["offerId"] = offer
        return httpx.Response(200, json=body)

    def prebook(req):
        assert req.url.path == "/v3.0/rates/prebook"
        offer = json.loads(req.content)["offerId"]
        seen.append(("prebook", offer))
        if offer == stale:
            return httpx.Response(409, json={"error": {"code": 2001}})
        assert offer == fresh
        return httpx.Response(200, json={"sandbox": True, "data": {
            "hotelId": "lp123", "offerId": fresh, "prebookId": "new-prebook",
            "transactionId": "tr_review", "secretKey": "pi_review_secret_fixture",
            "checkin": QUERY["checkin"], "checkout": QUERY["checkout"],
            "price": 1300, "currency": "HKD",
            "roomTypes": [{"rates": [{"name": "Test room"}]}],
        }})

    runtime.hotel_rates.transport = httpx.MockTransport(rates_supplier)
    runtime.hotel_checkouts.transport = httpx.MockTransport(prebook)
    runtime.hotel_checkouts.card.transport = httpx.MockTransport(lambda req: httpx.Response(200, json={
        "id": "pi_review", "livemode": False, "amount": 130000,
        "currency": "hkd", "status": "requires_payment_method",
    }))
    reply = send(client, "帮我查沙盒酒店，香港，4月19日入住21日退房，1位成人，国籍代码HK", "old-quote")
    review = reply["hotel_checkout"]
    if legacy:
        with runtime.store.connection(write=True) as db:
            db.execute("UPDATE sandbox_hotel_checkouts SET data=json_remove(data,'$.nationality')")
    actions = CHECKOUT + review["id"] + "/actions"
    selection = {"action": "select", "number": 1, "version": review["version"],
                 "conversation_id": reply["conversation_id"]}
    response = client.post(actions, json=selection)
    if legacy:
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "HOTEL_REFRESH_NATIONALITY_REQUIRED"
        response = client.post(actions, json={**selection, "nationality": "HK"})
    response.raise_for_status()
    result = response.json()
    assert result["state"] == "review" and result["quote"]["amount_minor"] == 130000
    assert seen == [("search", stale), ("prebook", stale), ("search", fresh), ("prebook", fresh)]
    assert not runtime.hotel_checkouts._get(review["id"], runtime.voice.conversations.owner({
        "kind": "owner", "session": client.cookies[COOKIE],
    }), reply["conversation_id"]).get("approved")


@pytest.mark.parametrize("lose_reply", [False, True])
@pytest.mark.parametrize("clarify", [False, True])
def test_hotel_booking_uses_one_approved_sandbox_payment(tmp_path, monkeypatch, lose_reply, clarify):
    c, runtime, model = start(tmp_path, monkeypatch)
    c = TestClient(c.app, base_url="https://testserver", headers={"X-Desk-Request":"1"})
    c.post("/api/session",json={"username":"owner","password":"fixture"}).raise_for_status()
    with runtime.store.connection(write=True) as db:
        db.execute("UPDATE personal_settings SET save_text_history=1 WHERE id=1")
    def search(req):
        if req.method == "GET":
            return catalogue(req)
        body = rates(1200).json()
        for option in body["data"][0]["roomTypes"]:
            option["offerId"] = "offer_sample_hotel"
        return httpx.Response(200, json=body)

    runtime.hotel_rates.transport = httpx.MockTransport(search)
    stripe_status = "requires_payment_method"
    checks = []
    bookings = []
    intent = "pi_sample"
    def processor(req):
        assert req.method == "GET" and req.url.path == "/v1/payment_intents/" + intent
        checks.append(stripe_status)
        return httpx.Response(200, json={
            "id": intent, "livemode": False, "amount": 122000, "currency": "hkd", "status": stripe_status,
        })

    runtime.hotel_checkouts.card.transport = httpx.MockTransport(processor)

    def provider(req):
        nonlocal stripe_status
        if req.url.path == "/v3.0/rates/prebook":
            assert req.method == "POST" and json.loads(req.content) == {
                "offerId": "offer_sample_hotel", "usePaymentSdk": True,
            }
            return httpx.Response(200, json={"sandbox": True, "data": {
                "hotelId": "lp123", "offerId": "offer_sample_hotel", "prebookId": "test-prebook",
                "transactionId": "tr_sample", "secretKey": intent + "_secret_sample",
                "checkin": QUERY["checkin"], "checkout": QUERY["checkout"], "price": 1220, "currency":"HKD",
                "roomTypes": [{"rates": [{"name":"King Room", "cancellationPolicies":{"refundableTag":"NRFN"}}]}],
            }})
        if req.url.path == "/v3.0/rates/book":
            assert stripe_status == "requires_capture" and not bookings
            body = json.loads(req.content)
            assert body["payment"] == {"method":"TRANSACTION_ID", "transactionId":"tr_sample"}
            assert body["prebookId"] == "test-prebook" and body["guests"][0]["email"].endswith("@example.com")
            bookings.append(body["clientReference"])
            assert body["customTags"] == {"ALICE_HOTEL_REVIEW": bookings[0]}
            stripe_status = "succeeded"
            if lose_reply:
                raise httpx.ReadTimeout("lost after commit")
            return httpx.Response(200, json={"data": {"bookingId":"test-booking"}})
        if req.url.path == "/v3.0/bookings/":
            assert req.url.params["sandbox"] == "1" and bookings[0] in req.url.params["customTags"]
            return httpx.Response(200, json={"data":[{"bookingId":"test-booking","clientReference":bookings[0]}]})
        assert req.url.path == "/v3.0/bookings/test-booking"
        return httpx.Response(200, json={"data": {
            "bookingId":"test-booking", "sandbox":1, "clientReference":bookings[0], "prebookId":"test-prebook",
            "hotelId":"lp123", "checkin":QUERY["checkin"], "checkout":QUERY["checkout"], "adults":1,
            "currency":"HKD","price":1220,"status":"CONFIRMED","paymentStatus":"succeeded",
            "hotelConfirmationCode":"TEST-ROOM",
        }})

    runtime.hotel_checkouts.transport = httpx.MockTransport(provider)
    if clarify:
        model.next_calls = []
        model.final = "你哪天入住和退房？几位成人，国籍代码是什么？"
        first = send(c, "帮我测试预定香港酒店", "hotel-intro")
        assert "hotel_checkout" not in first and not checks and not bookings
        model.next_calls = [("hotel_rate_search", QUERY)]
        reply = send(c, "4月19日入住，21日退房，一个成人，国籍代码HK", "hotel", first["conversation_id"])
    else:
        reply = send(c, "帮我测试预定香港酒店，4月19日至21日，一个成人，国籍代码HK", "hotel")
    review = reply["hotel_checkout"]
    assert "offer_sample_hotel" not in json.dumps(review) and not bookings and not checks
    path = CHECKOUT + review["id"]
    chat = reply["conversation_id"]
    assert any(
        turn.get("hotelReview") == {"id": review["id"], "chat": chat}
        for turn in c.get("/api/assistant/continuity").json()["turns"]
    )
    other = TestClient(c.app, headers={"X-Desk-Request":"1"})
    other.post("/api/session",json={"username":"owner","password":"fixture"}).raise_for_status()
    assert other.get(path, params={"conversation_id":chat}).status_code == 404
    actions = path+"/actions"
    select = c.post(actions,json={"conversation_id":chat,"version":review["version"],"action":"select","number":1})
    select.raise_for_status()
    selected = select.json()
    assert selected["quote"]["amount_minor"]==122000 and selected["quote"]["room"]=="King Room"
    assert not bookings and checks == ["requires_payment_method"]
    assert "_secret_" not in json.dumps(selected)
    approval={"conversation_id":chat,"version":selected["version"],"amount_minor":122000,
              "currency":"HKD","confirm_purchase":True}
    assert c.post(path+"/test-card",json={**approval,"amount_minor":120000}).status_code==409
    started=c.post(path+"/test-card",json=approval)
    started.raise_for_status()
    assert started.headers["cache-control"]=="no-store"
    started=started.json()
    assert started["card"]["publishable_key"].startswith("pk_test_")
    assert not bookings
    assert c.post(path+"/test-card",json=approval).status_code==409
    stripe_status = "requires_capture"
    status={"conversation_id":chat,"version":started["view"]["version"],"action":"status"}
    first=c.post(actions,json=status)
    first.raise_for_status()
    if lose_reply:
        assert first.json()["state"]=="submitting"
    else:
        assert first.json()["receipt"]["paid"] is True
    from desk.hotel_checkout import HotelCheckouts
    restarted = HotelCheckouts(runtime)
    restarted.transport = runtime.hotel_checkouts.transport
    owner={"kind":"owner","session":c.cookies[COOKIE]}
    completed=restarted.status(owner,chat,review["id"])
    assert completed["state"]=="completed"
    assert completed["receipt"]=={"booking_id":"test-booking","confirmation":"TEST-ROOM","paid":True}
    assert len(bookings)==1
    assert c.get(path, params={"conversation_id":chat}).json() == completed
