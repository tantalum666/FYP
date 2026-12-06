"""The selected travel supplier fences old approvals and keeps both Nuitée environments distinct."""

import json

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import COOKIE, create_app
from desk.flight_booking.nuitee_sandbox import credentials
from desk.store import DomainError
from desk.vault import Vault
from test_classroom_flight import AgencyAir, Merchant
from test_market_flight_conversation import send
from test_nuitee_card import NOW, QUERY
from desk.flight_booking.agency_card import AgencyTestCard


WORDS = "帮我查4月19日香港飞北京首都，单程，1人，20公斤托运行李"
PATH = "/api/assistant/flight-checkouts/"


def opened(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_TRAVEL_SUPPLIER", "nuitee")
    monkeypatch.setenv("DESK_LETSFG_SANDBOX_ENABLED", "1")
    monkeypatch.delenv("DESK_NUITEE_PRODUCTION_PROFILE", raising=False)
    app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: NOW, connector_configs=())
    client = TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    return client, app.state.runtime


def test_retired_supplier_cannot_search_or_reconnect_and_sandbox_stays_explicit(tmp_path, monkeypatch):
    c, runtime = opened(tmp_path, monkeypatch)
    service = runtime.live_flight_checkouts
    air, merchant = AgencyAir(), Merchant()
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.nuitee.transport = httpx.MockTransport(air.handle)
    service.agency_card = AgencyTestCard(merchant)

    def forbidden(_):
        pytest.fail("retired supplier reached its network transport")

    runtime.live_flight_provider.transport = httpx.MockTransport(forbidden)
    runtime.flight_bookings.provider.transport = httpx.MockTransport(forbidden)
    runtime.letsfg_auth.transport = httpx.MockTransport(forbidden)
    who = {"kind": "owner", "id": "owner", "session": c.cookies[COOKIE]}
    assert not runtime.flight_bookings.enabled
    assert "letsfg" not in {x["id"] for x in c.get("/api/apps").json()["apps"]}
    assert c.post("/api/apps/letsfg/connect").status_code == 404
    assert c.get("/api/apps/letsfg/callback?state=previous&code=expired").status_code == 404
    with pytest.raises(DomainError, match="FLIGHT_LETSFG_RETIRED"):
        runtime.letsfg_auth.grant(who)
    with pytest.raises(DomainError, match="FLIGHT_LETSFG_RETIRED"):
        runtime.flight_bookings.provider.request("GET", "bookings/history")

    incoming = send(c, WORDS, "production-key-missing")
    view = incoming["live_flight_checkout"]
    assert view["state"] == "source" and view["provider"] == "nuitee_production"
    assert not view["choices"] and "生产密钥" in incoming["message"]
    chat_id = incoming["conversation_id"]
    chat = runtime.voice.conversations.entries[chat_id]
    archived = service.insert({
        "active": True, "provider": "letsfg", "market": view["market"],
        "receipt": {"pnr": "PRESERVED", "action_url": "https://letsfg.co/old-action"}
    }, "old", who, chat, state="review")
    result = c.get(PATH + archived["id"], params={"conversation_id": chat_id}).json()
    assert result["state"] == "retired_supplier" and result["receipt"] == {"pnr": "PRESERVED"}
    for action in ("search", "select", "verify_seller"):
        answer = c.post(PATH + archived["id"] + "/actions", json={
            "action": action, "conversation_id": chat_id, "version": archived["version"],
        })
        assert answer.status_code == 409 and answer.json()["error"]["code"] == "FLIGHT_LETSFG_RETIRED"
    sandbox = send(c, "用测试卡", "explicit-sandbox", chat_id)["live_flight_checkout"]
    assert sandbox["provider"] == "nuitee_sandbox" and sandbox["state"] == "offers"
    assert not air.orders and not merchant.writes


def test_nuitee_production_rates_verify_without_dispatching_a_payment(tmp_path, monkeypatch):
    c, runtime = opened(tmp_path, monkeypatch)
    service = runtime.live_flight_checkouts
    production = service.production_rates
    production.keys = {"private": "prod_" + "p" * 22}
    synthetic = AgencyAir().raw()
    offer = json.loads(json.dumps(synthetic))
    offer["offerId"] = "prod-doc-fixture"
    carrier = offer["segments"][0]["carrier"]
    carrier.update(marketingName="Cathay Pacific", marketingCode="CX")
    requests = []

    def upstream(req):
        assert req.headers["x-api-key"].startswith("prod_")
        path = req.url.path
        requests.append(path.rsplit("/", 1)[-1])
        if path.endswith("/rates"):
            assert json.loads(req.content)["legs"] == [
                {"origin": "HKG", "destination": "PEK", "date": QUERY["departure"]}
            ]
            return httpx.Response(200, json={"data": [
                {"searchId": offer["searchId"], "journeys": [
                    {**offer, "offers": [offer]}, {**synthetic, "offers": [synthetic]}
                ]}
            ]})
        assert path.endswith("/verify") and json.loads(req.content) == {"offerId": offer["offerId"]}
        return httpx.Response(200, json={"data": [{"searchId": offer["searchId"], "journey": offer}]})

    production.transport = httpx.MockTransport(upstream)
    result = send(c, WORDS, "official-production-contract")
    view, chat_id = result["live_flight_checkout"], result["conversation_id"]
    assert view["provider"] == "nuitee_production" and view["state"] == "offers"
    assert len(view["choices"]) == 1 and view["choices"][0]["outbound"][0]["carrier"] == "CX"
    checked = c.post(PATH + view["id"] + "/actions", json={
        "action": "select", "conversation_id": chat_id, "version": view["version"], "number": 1,
    }).json()
    assert checked["state"] == "quote_verified" and checked["choices"][0]["checked_bag_kg"] == 23
    result = c.post(PATH + view["id"] + "/confirm", json={
        "conversation_id": chat_id, "version": checked["version"], "currency": "HKD",
        "amount_minor": checked["choices"][0]["total_minor"], "confirm_purchase": True,
        "passengers": [{"name": "Example"}], "contact_email": "example@example.com",
    })
    assert result.status_code == 409 and result.json()["error"]["code"] == "FLIGHT_NUITEE_PRODUCTION_PAYMENT_REQUIRED"
    assert requests == ["rates", "verify"]

    production.transport = httpx.MockTransport(lambda _: httpx.Response(403))
    denied = send(c, WORDS, "entitlement-missing")
    assert denied["live_flight_checkout"]["routes"][0]["reason"] == "FLIGHT_NUITEE_PRODUCTION_ACCESS_REQUIRED"


def test_production_profile_uses_only_its_private_key(tmp_path):
    tmp_path.chmod(0o700)
    vault = Vault(tmp_path)
    account = tmp_path / "account.sealed"
    account.write_text(vault.encrypt(json.dumps({"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22})))
    account.chmod(0o600)
    assert credentials(tmp_path)
    assert credentials(tmp_path, production=True) is None
    account.write_text(vault.encrypt(json.dumps({"private": "prod_" + "s" * 22})))
    assert credentials(tmp_path, production=True)["private"].startswith("prod_")
    assert credentials(tmp_path) is None
