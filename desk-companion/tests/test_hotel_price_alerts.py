"""Read the same room in the background. Only the owner can renew a test review."""

from datetime import timedelta
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from test_commerce_price_watches import ROOT, nudge_count
from test_market_flight_conversation import send
from test_nuitee_hotel_rates import QUERY, catalogue, rates, start


@pytest.fixture
def room(tmp_path, monkeypatch):
    original, rt, model = start(tmp_path, monkeypatch)
    client = TestClient(
        original.app, base_url="https://testserver", headers={"X-Desk-Request": "1"}
    )
    client.post(
        "/api/session", json={"username": "owner", "password": "fixture"}
    ).raise_for_status()
    now = [rt.store.clock()]
    monkeypatch.setattr(rt.store, "clock", lambda: now[0])
    monkeypatch.setattr(rt.price_watches, "_allowed", lambda db: (True, False))
    calls = []
    spec = {"amount": 1200, "room": "King", "board": "Breakfast", "policy": "RFN"}

    def details():
        return {
            "name": spec["room"],
            "boardName": spec["board"],
            "cancellationPolicies": {"refundableTag": spec["policy"]},
        }

    def search(req):
        if req.method == "GET":
            return catalogue(req)
        calls.append("rates")
        args = json.loads(req.content)
        assert args["checkin"] == QUERY["checkin"] and args["checkout"] == QUERY["checkout"]
        assert args["guestNationality"] == "HK" and args["occupancies"] == [{"adults": 1}]
        if len(calls) > 1:
            assert args["hotelIds"] == ["lp123"]
        data = rates(spec["amount"]).json()
        offer = data["data"][0]["roomTypes"][-1]
        offer.update(offerId="option_" + str(spec["amount"]), rates=[details()])
        data["data"][0]["roomTypes"] = [offer]
        return httpx.Response(200, json=data)

    def prebook(req):
        assert req.url.path == "/v3.0/rates/prebook"
        calls.append("prebook")
        token = json.loads(req.content)["offerId"]
        assert token == "option_" + str(spec["amount"])
        return httpx.Response(
            200,
            json={
                "sandbox": True,
                "data": {
                    "hotelId": "lp123",
                    "offerId": token,
                    "prebookId": "prebook-" + token,
                    "transactionId": "tr_review",
                    "secretKey": "pi_review_secret_fixture",
                    "checkin": QUERY["checkin"],
                    "checkout": QUERY["checkout"],
                    "currency": "HKD",
                    "price": spec["amount"],
                    "roomTypes": [{"rates": [details()]}],
                },
            },
        )

    def intent(req):
        assert req.method == "GET" and req.url.path == "/v1/payment_intents/pi_review"
        calls.append("intent")
        return httpx.Response(
            200,
            json={
                "id": "pi_review",
                "amount": spec["amount"] * 100,
                "currency": "hkd",
                "status": "requires_payment_method",
                "livemode": False,
            },
        )

    rt.hotel_rates.transport = httpx.MockTransport(search)
    rt.hotel_checkouts.transport = httpx.MockTransport(prebook)
    rt.hotel_checkouts.card.transport = httpx.MockTransport(intent)
    j = send(
        client, "帮我查沙盒酒店，香港，4月19日入住21日退房，1位成人，国籍代码HK", "source-room"
    )
    card = j["hotel_checkout"]
    path = "/api/assistant/hotel-checkouts/" + card["id"]
    assert not any(o["kind"] == "hotel" for o in client.get(ROOT).json()["sources"])
    review = client.post(
        path + "/actions",
        json={
            "action": "select",
            "number": 1,
            "version": card["version"],
            "conversation_id": j["conversation_id"],
        },
    )
    review.raise_for_status()
    data = review.json()
    assert data["quote"]["amount_minor"] == 120000 and data["selected"] == 1
    body = {
        "kind": "hotel",
        "source_id": card["id"],
        "source_version": data["version"],
        "ceiling_minor": 100000,
        "hours": 1,
        "interval_minutes": 5,
    }
    return client, rt, spec, now, calls, body, j["conversation_id"]


def test_one_alert_can_reopen_only_the_original_room_at_the_new_total(room):
    client, rt, spec, now, calls, body, chat = room
    source = next(s for s in client.get(ROOT).json()["sources"] if s["kind"] == "hotel")
    assert source["source_version"] == body["source_version"] and source["last_minor"] == 120000
    assert all(part in source["label"] for part in ("King", "Breakfast", "RFN", QUERY["checkin"]))
    assert client.post(ROOT, json={**body, "source_version": 1}).status_code == 409
    w = client.post(ROOT, json=body)
    assert w.is_success, w.text
    w = w.json()
    spec["amount"] = 900
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    rt.price_watches.advance()
    assert calls == ["rates", "prebook", "intent", "rates"]
    assert nudge_count(rt, w) == 1
    path = ROOT + "/" + w["id"] + "/hotel-review"
    spec["amount"] = 1150
    assert client.post(path, json={}).status_code == 409
    assert calls.count("prebook") == 1
    spec["amount"] = 900
    response = client.post(path, json={})
    assert response.is_success, response.text
    assert response.json() == {"id": body["source_id"], "chat": chat}
    # Reopening the same still-valid total never creates another intent.
    assert client.post(path, json={}).is_success
    assert calls.count("prebook") == 2 and calls.count("intent") == 2
    with rt.store.connection() as db:
        (stored,) = db.execute("select data from sandbox_hotel_checkouts").fetchall()
        record = json.loads(stored[0])
        assert record["state"] == "review" and record["quote"]["amount_minor"] == 90000
        assert record.get("approved") is None
    assert not client.get("/api/assistant/purchases").json()["purchases"]


@pytest.mark.parametrize(
    ("field", "changed"), [("room", "Twin"), ("board", "Room Only"), ("policy", "NRFN")]
)
def test_different_rate_is_never_a_price_drop(room, field, changed):
    client, rt, spec, now, calls, body, _ = room
    watch = client.post(ROOT, json=body).json()
    now[0] += timedelta(minutes=6)
    spec.update({field: changed, "amount": 300})
    rt.price_watches.advance()
    assert not nudge_count(rt, watch)
    assert calls.count("prebook") == 1 and calls.count("intent") == 1


def test_price_watch_stops_before_approved_or_replaced_hotel(room):
    client, rt, spec, now, calls, body, _ = room
    watch = client.post(ROOT, json=body).json()
    with rt.store.connection(write=True) as db:
        db.execute("UPDATE sandbox_hotel_checkouts set data=json_set(data,'$.approved',120000)")
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert not nudge_count(rt, watch)
    assert calls == ["rates", "prebook", "intent"]
    assert client.post(ROOT + "/" + watch["id"] + "/hotel-review", json={}).status_code == 409
