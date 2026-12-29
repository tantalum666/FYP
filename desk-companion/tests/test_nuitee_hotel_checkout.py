import json
from datetime import timedelta

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import COOKIE
from desk.commerce_chat import follow_orders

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
@pytest.mark.parametrize("leave_page", [False, True])
def test_hotel_booking_uses_one_approved_sandbox_payment(
    tmp_path, monkeypatch, lose_reply, clarify, leave_page,
):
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
    amounts = {}
    checks = []
    bookings = []
    intent = "pi_sample"
    def processor(req):
        assert req.method == "GET" and req.url.path == "/v1/payment_intents/" + intent
        checks.append(stripe_status)
        return httpx.Response(200, json={
            "id": intent, "livemode": False, "amount": 122000, "currency": "hkd", "status": stripe_status,
            **amounts,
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
    if clarify:
        selection = send(c, "嗯那就选第一家吧", "hotel-select", chat)
        selected = selection["hotel_checkout"]
        assert selected["id"] == review["id"] and "1,220.00" in selection["message"]
        replay = send(c, "嗯那就选第一家吧", "hotel-select", chat)
        assert replay["hotel_checkout"] == selected
    else:
        select = c.post(actions,json={"conversation_id":chat,"version":review["version"],"action":"select","number":1})
        select.raise_for_status()
        selected = select.json()
    assert selected["quote"]["amount_minor"]==122000 and selected["quote"]["room"]=="King Room"
    assert selected["quote"]["previous_minor"] == 120000
    status_reply = send(c, "现在有什么需要我确认？", "pending-stay", chat)
    assert status_reply["total"] == 1 and "酒店卡" in status_reply["message"]
    assert "1,220.00" in status_reply["message"]
    assert send(c, "确认付款", "ambiguous-payment", chat)["kind"] == "clarify"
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
    purchases = "/api/assistant/purchases"
    hotel_history = purchases + "?kind=hotels"
    assert c.get(hotel_history).json()["purchases"] == []
    assert c.post(path+"/test-card",json=approval).status_code==409
    if leave_page:
        # Closing the tab before a successful confirmation cannot authorize a booking.
        now = runtime.store.clock() + timedelta(seconds=31)
        runtime.store.clock = lambda: now
        follow_orders(runtime)
        assert not bookings
        now += timedelta(seconds=16)
    stripe_status = "requires_capture"
    status={"conversation_id":chat,"version":started["view"]["version"],"action":"status"}
    if not leave_page and not lose_reply and not clarify:
        amounts["amount_capturable"] = 119900
        assert c.post(actions, json=status).status_code == 502 and not bookings
        amounts.clear()
    if leave_page:
        follow_orders(runtime)
        first = c.get(path, params={"conversation_id": chat})
    else:
        first = c.post(actions, json=status)
    first.raise_for_status()
    if lose_reply:
        assert first.json()["state"]=="submitting"
    else:
        assert first.json()["receipt"]["paid"] is True
    (hotel,) = c.get(hotel_history).json()["purchases"]
    assert hotel["id"] == review["id"] and hotel["at"]
    assert "confirmation" not in hotel and "payment_session" not in hotel
    assert hotel["status"] == ("checking" if lose_reply else "hotel_paid")
    assert c.get(purchases + "?kind=flights").json()["purchases"] == []
    detail_path = purchases + "/hotel/" + review["id"]
    assert other.get(detail_path, params={"verify": "true"}).status_code == 404
    verified = c.get(detail_path, params={"verify": "true"}).json()
    assert verified["confirmation"] == "TEST-ROOM" and verified["charged_minor"] == 122000
    assert verified["payment_basis"] == "intent_and_booking" and "amount_received_minor" not in verified
    assert verified["room"] == "King Room" and verified["verified_at"]
    assert verified["status"] == "hotel_paid" and len(bookings) == 1
    if not leave_page and not lose_reply and not clarify:
        for invalid in (None, True, 122000.0, 120000):
            amounts["amount_received"] = invalid
            assert c.get(detail_path, params={"verify": "true"}).status_code == 409
        amounts["amount_received"] = 122000
        full = c.get(detail_path, params={"verify": "true"}).json()
        assert full["amount_received_minor"] == 122000 and full["payment_basis"] == "captured"
        assert len(bookings) == 1
        amounts.clear()
    assert "_secret_" not in json.dumps(verified)
    assert c.get(path, params={"conversation_id": chat}).json() == first.json()
    from desk.hotel_checkout import HotelCheckouts
    restarted = HotelCheckouts(runtime)
    restarted.transport = runtime.hotel_checkouts.transport
    owner={"kind":"owner","session":c.cookies[COOKIE]}
    if leave_page:
        now += timedelta(minutes=1)
        restarted.follow_one()
        restarted.follow_one()
        completed = restarted.view(owner, chat, review["id"])
    else:
        completed = restarted.status(owner,chat,review["id"])
    assert completed["state"]=="completed"
    assert completed["receipt"]=={"booking_id":"test-booking","confirmation":"TEST-ROOM","paid":True}
    assert len(bookings)==1
    assert c.get(path, params={"conversation_id":chat}).json() == completed
    with runtime.store.connection(write=True) as db:
        db.execute("UPDATE sandbox_hotel_checkouts SET data=json_remove(data,'$.purchase_at')")
    (legacy,) = c.get(purchases).json()["purchases"]
    assert legacy["at"] is None and legacy["charged_minor"] == 122000
    history_reply = send(c, "帮我查一下我的酒店订单", "order-history", chat)
    assert history_reply["purchase_filter"] == "hotels"
    assert "TEST-ROOM" not in json.dumps(history_reply)
    assert len(bookings) == 1


def test_unavailable_room_changes_dates_at_same_property_without_reusing_a_payment(tmp_path, monkeypatch):
    client, runtime, model = start(tmp_path, monkeypatch)
    client = TestClient(client.app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    model.next_calls = [("hotel_rate_search", {**QUERY, "hotel_name": "Fixture Harbour", "environment": "sandbox"})]
    searches, prebooks = [], []

    def room(token, name, amount, cancellation):
        return {
            "offerId": token, "offerRetailRate": {"currency": "HKD", "amount": amount},
            "rates": [{"name": name, "boardName": "Room Only", "cancellationPolicies": {
                "refundableTag": cancellation,
                "cancelPolicyInfos": [{"type": "amount", "currency": "HKD", "amount": amount,
                                       "cancelTime": "2030-04-20 16:00:00", "timezone": "GMT"}],
            }}],
        }

    def inventory(request):
        if request.method == "GET":
            return catalogue(request)
        payload = json.loads(request.content)
        assert payload["hotelIds"] == ["lp123"] and payload["guestNationality"] == "HK"
        assert payload["occupancies"] == [{"adults": 1}]
        searches.append(payload["checkin"])
        if len(searches) == 2:
            # A different room at the same hotel cannot silently replace the selection.
            options = [room("other-current", "Twin room", 950, "NRFN")]
        elif len(searches) == 3:
            return httpx.Response(409, json={"error": {"code": 2001}})
        elif len(searches) == 4:
            options = [room("new-stay", "Harbour king", 1350, "RFN")]
        else:
            options = [room("room-twin", "Twin room", 1300, "NRFN"),
                       room("room-king", "Harbour king", 1200, "RFN")]
        return httpx.Response(200, json={"sandbox": True, "data": [{"hotelId": "lp123", "roomTypes": options}]})

    def prebook(request):
        assert request.url.path.endswith("/rates/prebook")
        token = json.loads(request.content)["offerId"]
        prebooks.append(token)
        if token == "room-king":
            return httpx.Response(409, json={"error": {"code": 2001}})
        assert token == "new-stay"
        return httpx.Response(200, json={"sandbox": True, "data": {
            "hotelId": "lp123", "offerId": token, "prebookId": "test-prebook",
            "transactionId": "tr_test", "secretKey": "pi_test_secret_xyz",
            "checkin": "2030-04-22", "checkout": "2030-04-23", "price": 1350, "currency": "HKD",
            "roomTypes": [room(token, "Harbour king", 1350, "RFN")],
        }})

    runtime.hotel_rates.transport = httpx.MockTransport(inventory)
    runtime.hotel_checkouts.transport = httpx.MockTransport(prebook)
    runtime.hotel_checkouts.card.transport = httpx.MockTransport(lambda req: httpx.Response(200, json={
        "id": "pi_test", "livemode": False, "amount": 135000, "currency": "hkd",
        "status": "requires_payment_method",
    }))
    initial = send(client, "我要订测试酒店，Fixture Harbour", "named-hotel")
    view = initial["hotel_checkout"]
    assert [item["room"] for item in view["options"]] == ["Harbour king", "Twin room"]
    chat = initial["conversation_id"]
    stale = send(client, "订第一个房型", "select-king", chat)["hotel_checkout"]
    assert stale["unavailable_option"] == 1 and not stale.get("quote") and prebooks == ["room-king"]
    assert stale["options"][0]["withdrawn"] is True
    comparison = send(client, "比较一下", "skip-withdrawn", chat)
    assert "第 2 项" in comparison["message"] and "1,300" in comparison["message"]
    model.next_calls = [("review_current_offer", {"category": "hotel", "action": "lowest_refundable"})]
    no_match = send(client, "只考虑能退的里面便宜的那种", "refund-request", chat)
    assert "没有明确标注可退款" in no_match["message"] and prebooks == ["room-king"]
    path = CHECKOUT + view["id"]
    change = {"conversation_id": chat, "version": stale["version"], "number": 1,
              "action": "change_dates", "checkin": "2030-04-22", "checkout": "2030-04-23"}
    assert client.post(path + "/actions", json={**change, "checkout": "2030-04-21"}).status_code == 422
    assert client.post(path + "/actions", json=change).status_code == 409
    assert client.get(path, params={"conversation_id": chat}).json() == stale
    updated = client.post(path + "/actions", json=change).json()
    assert updated["stay"]["checkin"] == "2030-04-22" and updated["state"] == "offers"
    assert updated["options"][0]["amount_minor"] == 135000 and not updated.get("quote")
    assert client.post(path + "/actions", json=change).status_code == 409
    chosen = send(client, "选第一项", "new-stay-choice", chat)["hotel_checkout"]
    assert chosen["quote"]["room"] == "Harbour king"
    assert chosen["quote"]["cancellation_fees"] == [
        {"at": "2030-04-20T16:00", "timezone": "GMT", "amount_minor": 135000},
    ]
    assert searches == ["2030-04-19", "2030-04-19", "2030-04-22", "2030-04-22"]
    assert prebooks == ["room-king", "new-stay"]
    assert client.get("/api/assistant/purchases?kind=hotels").json()["purchases"] == []
    approval = {"conversation_id": chat, "version": chosen["version"], "amount_minor": 135000,
                "currency": "HKD", "confirm_purchase": True}
    started = client.post(path + "/test-card", json=approval).json()["view"]
    assert not started.get("can_retry_test_card")
    checked = client.post(path + "/actions", json={
        "conversation_id": chat, "version": started["version"], "action": "status",
    }).json()
    assert checked.get("can_retry_test_card") is True
    assert not client.get(path, params={"conversation_id": chat}).json().get("can_retry_test_card")
    now = runtime.store.clock() + timedelta(minutes=16)
    runtime.store.clock = lambda: now
    status = {"conversation_id": chat, "version": started["version"], "action": "status"}
    runtime.hotel_checkouts.card.transport = httpx.MockTransport(lambda req: httpx.Response(200, json={
        "id": "pi_test", "livemode": False, "amount": 135000, "currency": "hkd", "status": "processing",
    }))
    protected = client.post(path + "/actions", json=status).json()
    assert protected["state"] == "card_pending" and not protected.get("can_retry_test_card")
    runtime.hotel_checkouts.card.transport = httpx.MockTransport(lambda req: httpx.Response(200, json={
        "id": "pi_test", "livemode": False, "amount": 135000, "currency": "hkd", "status": "requires_payment_method",
    }))
    closed = client.post(path + "/actions", json=status).json()
    assert closed["state"] == "offers" and closed["reason"] == "unpaid_review_closed"
    assert "quote" not in closed and client.post(path + "/test-card", json=approval).status_code == 409
    assert client.get("/api/assistant/purchases?kind=hotels").json()["purchases"] == []
