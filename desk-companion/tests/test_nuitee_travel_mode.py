"""The selected travel supplier fences old approvals and keeps both Nuitée environments distinct."""

import json
from threading import Event
from time import monotonic, sleep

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
from session_protocol_fixture import install_session_protocol
from test_home_continuity import preferences


WORDS = "帮我查4月19日香港飞北京首都，单程，1人，20公斤托运行李"
PATH = "/api/assistant/flight-checkouts/"


@pytest.mark.parametrize("forget", [False, True])
def test_desk_search_returns_before_supplier_and_keeps_visible_positions(tmp_path, monkeypatch, forget):
    client, runtime = opened(tmp_path, monkeypatch)
    service = runtime.live_flight_checkouts
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.agency_card = AgencyTestCard(Merchant())
    started = {code: Event() for code in ("PEK", "PKX")}
    release = Event()
    requests = []

    def supplier(request):
        assert request.url.path.endswith("/flights/rates")
        destination = json.loads(request.content)["legs"][0]["destination"]
        requests.append(destination)
        started[destination].set()
        if destination == "PEK":
            assert release.wait(6)
        air = AgencyAir()
        air.price = 800 if destination == "PEK" else 1200
        offer = air.raw()
        offer["segments"][0]["destinationCode"] = destination
        offer.update(searchId="cached-search", offerId="cached-offer")
        return httpx.Response(200, json={"data": [{
            "searchId": offer["searchId"],
            "journeys": [{"segments": offer["segments"], "offers": [offer]}],
        }]})

    service.nuitee.transport = httpx.MockTransport(supplier)
    service.start_lookups()
    try:
        first = send(client, "帮我查测试机票", "intro")
        chat = first["conversation_id"]
        message = "香港去北京，4月19号出发，单程，一位成人，15公斤行李"
        result = send(client, message, "trip", chat)["live_flight_checkout"]
        assert result["state"] == "searching" and not result["choices"]
        assert all(done.wait(2) for done in started.values())
        path = PATH + result["id"]
        owner = {"kind": "owner", "session": client.cookies[COOKIE]}

        def progress():
            return client.post(path + "/actions", json={
                "conversation_id": chat, "version": result["version"], "action": "status",
            }).json()

        end = monotonic() + 4
        partial = progress()
        while not partial["choices"] and monotonic() < end:
            sleep(.02)
            partial = progress()
        assert partial["state"] == "searching"
        assert partial["choices"][0]["outbound"][0]["destination"] == "PKX"
        assert send(client, message, "trip", chat)["live_flight_checkout"]["id"] == result["id"]
        if forget:
            service.forget_chat(owner, chat)
        release.set()
        while service.lookups.pending and monotonic() < end:
            sleep(.02)
        assert not service.lookups.pending and sorted(requests) == ["PEK", "PKX"]
        if forget:
            assert client.get(path, params={"conversation_id": chat}).status_code == 404
            return
        complete = progress()
        assert complete["state"] == "offers"
        assert [o["outbound"][0]["destination"] for o in complete["choices"]] == ["PKX", "PEK"]
        assert complete["choices"][0]["total_minor"] > complete["choices"][1]["total_minor"]
        selected = []
        monkeypatch.setattr(service, "_refresh_offer", lambda who, row, n: selected.append(
            row["offers"][n - 1]["outbound"][0]["destination"]
        ))
        select = {"conversation_id": chat, "version": partial["version"], "action": "select"}
        assert client.post(path + "/actions", json={**select, "number": 2}).status_code == 409
        assert client.post(path + "/actions", json={**select, "number": 1}).status_code == 200
        assert selected == ["PKX"]
        assert client.post(path + "/actions", json={
            **select, "action": "search", "version": complete["version"],
        }).status_code == 200
        assert client.post(path + "/actions", json={**select, "number": 1}).status_code == 409
        assert selected == ["PKX"]
    finally:
        release.set()
        service.stop_lookups()


def opened(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_TRAVEL_SUPPLIER", "nuitee")
    monkeypatch.setenv("DESK_LETSFG_SANDBOX_ENABLED", "1")
    monkeypatch.delenv("DESK_NUITEE_PRODUCTION_PROFILE", raising=False)
    app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: NOW, connector_configs=())
    client = TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    return client, app.state.runtime


def test_clean_install_does_not_offer_legacy_travel_even_with_an_old_sandbox_flag(tmp_path, monkeypatch):
    monkeypatch.delenv("DESK_TRAVEL_SUPPLIER", raising=False)
    monkeypatch.delenv("DESK_NUITEE_PRODUCTION_PROFILE", raising=False)
    monkeypatch.delenv("DESK_NUITEE_SANDBOX_PROFILE", raising=False)
    monkeypatch.setenv("DESK_LETSFG_SANDBOX_ENABLED", "1")
    app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: NOW, connector_configs=())
    with TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"}) as client:
        client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
        assert "letsfg" not in {a["id"] for a in client.get("/api/apps").json()["apps"]}
        assert not app.state.runtime.flight_bookings.enabled
        first = send(client, "帮我买机票", "start")
        reply = send(client, "香港去羽田，19号出发，单程", "journey", first["conversation_id"])
        card = reply["live_flight_checkout"]
        assert card["provider"] == "nuitee_production" and card["state"] == "source"
        assert not card["choices"] and "Nuitée" in reply["message"]
        assert card["reason"] == "FLIGHT_NUITEE_PRODUCTION_KEY_REQUIRED"
        assert not card["test_search_available"] and "走一遍测试" not in reply["message"]
        assert client.post("/api/apps/letsfg/connect").status_code == 404


@pytest.mark.parametrize("environment", ["production", "sandbox"])
def test_voice_search_requires_a_current_source_but_not_a_payment_merchant(tmp_path, monkeypatch, environment):
    from desk.voice_commerce import quote_tools

    monkeypatch.delenv("DESK_NUITEE_SANDBOX_PROFILE", raising=False)
    client, rt = opened(tmp_path, monkeypatch)
    principal = {"kind": "owner", "session": client.cookies[COOKIE]}
    service = rt.live_flight_checkouts
    assert not service.test_purchase_available and "live_flight_search" not in quote_tools(rt, principal)
    provider = service.nuitee if environment == "sandbox" else service.production_rates
    provider.keys = {"private": "fixture-" + environment}
    assert "live_flight_search" in quote_tools(rt, principal) and not service.test_purchase_available
    assert "live_flight_search" not in quote_tools(rt, {**principal, "kind": "device"})
    provider.keys = None
    assert "live_flight_search" not in quote_tools(rt, principal)


@pytest.mark.parametrize(("fragment", "later_group", "kg"), [
    ("，單程，要托運二十公斤的行李", 1, 20),
    ("，不要托运二十公斤的行李", 1, 0),
    ("，单程，手提行李二十公斤", 1, 0),
    ("另一趟要托运二十公斤", 2, 0),
])
def test_bag_caption_received_while_supplier_is_preparing_first_card(
    tmp_path, monkeypatch, fragment, later_group, kg
):
    from desk import voice_commerce
    from desk.conversation import memory_context

    client, runtime = opened(tmp_path, monkeypatch)
    service = runtime.live_flight_checkouts
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.agency_card = AgencyTestCard(Merchant())
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.open(owner, memory_context(runtime, True)[0])
    initial = "先演练一下，帮我查机票，四月十九号从香港飞北京。"
    group = ("call", 1)
    chat.append_voice_fragment("user", initial, *group)
    requests = []

    def rates(request):
        assert request.url.path.endswith("/flights/rates")
        requests.append(request.url.path)
        if len(requests) == 1:
            # Transcript arrives after the tool started but before any card exists.
            chat.append_voice_fragment("user", fragment, "call", later_group)
            assert voice_commerce.pending_baggage(chat, initial + fragment, group) is None
        air = AgencyAir()
        air.price = 400 if len(requests) == 1 else 1200
        offer = air.raw()
        offer.update(searchId="receipt", offerId="fare-" + str(len(requests)))
        return httpx.Response(200, json={"data": [{
            "searchId": "receipt", "journeys": [{"segments": offer["segments"], "offers": [offer]}],
        }]})

    service.nuitee.transport = httpx.MockTransport(rates)
    query = {**QUERY, "checked_bag_kg": 0, "environment": "sandbox"}
    event, _ = voice_commerce.prepare(
        runtime, owner, chat, "voice-no-bag", {"market_flight_request": query}, initial, "zh",
        voice_turn=group,
    )
    row = event["live_flight_checkout"]
    assert row["market"]["checked_bag_kg"] == kg
    assert len(requests) == (2 if kg else 1)
    assert row["choices"][0]["total_minor"] == (120000 if kg else 40000)
    assert len(service._rows(owner, chat.id)) == 1 and row["selected"] is None
    assert not client.get("/api/assistant/purchases").json()["purchases"]


def test_late_voice_bag_condition_replaces_only_the_unselected_search(tmp_path, monkeypatch):
    from desk import offer_review, voice_commerce
    from desk.conversation import memory_context

    client, runtime = opened(tmp_path, monkeypatch)
    service = runtime.live_flight_checkouts
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.agency_card = AgencyTestCard(Merchant())
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.open(owner, memory_context(runtime, True)[0])
    initial, final, release = Event(), Event(), Event()
    def rates(request):
        assert request.url.path.endswith("/flights/rates")
        first = not initial.is_set()
        if first:
            initial.set()
            assert release.wait(8)
        else:
            final.set()
        air = AgencyAir()
        air.price = 400 if first else 1200
        offer = air.raw()
        offer.update(searchId="receipt", offerId="stale" if first else "current")
        return httpx.Response(200, json={"data": [{
            "searchId": "receipt", "journeys": [{"segments": offer["segments"], "offers": [offer]}],
        }]})
    service.nuitee.transport = httpx.MockTransport(rates)
    service.start_lookups()
    try:
        words = "先演练一下，帮我查机票，四月十九号从香港飞北京。"
        group = ("line", 1)
        chat.append_voice_fragment("user", words, *group)
        query = {**QUERY, "checked_bag_kg": 0, "environment": "sandbox"}
        event, _ = voice_commerce.prepare(
            runtime, owner, chat, "voice-no-bag", {"market_flight_request": query}, words, "zh",
            voice_turn=group,
        )
        offer_review.remember(chat, event, voice_turn=group)
        before = event["live_flight_checkout"]
        assert initial.wait(3)
        extra = "，单程，要托运二十公斤的行李。"
        chat.append_voice_fragment("user", extra, *group)
        assert not voice_commerce.late_baggage(runtime, owner, chat, extra, ("line", 2))
        updated = voice_commerce.late_baggage(runtime, owner, chat, words + extra, group)
        assert final.wait(3)
        assert updated["id"] == before["id"] and updated["version"] > before["version"]
        assert updated["market"]["checked_bag_kg"] == 20
        release.set()
        until = monotonic() + 5
        while service.lookups.pending and monotonic() < until:
            sleep(.02)
        card = service.view(owner, chat.id, before["id"])
        assert card["state"] == "offers" and len(card["choices"]) == 1
        assert card["choices"][0]["total_minor"] == 120000
        assert not voice_commerce.late_baggage(runtime, owner, chat, extra, group)
        assert client.post(PATH + card["id"] + "/actions", json={
            "conversation_id": chat.id, "version": before["version"], "action": "select", "number": 1,
        }).status_code == 409
        assert not client.get("/api/assistant/purchases").json()["purchases"]
    finally:
        release.set()
        service.stop_lookups()


def test_flight_history_keeps_the_request_but_only_the_original_login_reopens_it(tmp_path, monkeypatch):
    c, runtime = opened(tmp_path, monkeypatch)
    model = install_session_protocol(runtime)
    preferences(c).raise_for_status()
    service = runtime.live_flight_checkouts
    air, merchant = AgencyAir(), Merchant()
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.nuitee.transport = httpx.MockTransport(air.handle)
    service.agency_card = AgencyTestCard(merchant)
    first = send(c, "帮我查测试机票", "ask")
    chat = first["conversation_id"]
    request = "香港去北京首都，19号出发，单程，一位成人，15公斤行李"
    found = send(c, request, "input", chat)
    ident = found["live_flight_checkout"]["id"]
    model.next_calls = [("review_current_offer", {"category": "flight", "action": "compare"})]
    comparison = send(c, "时间跟钱都算上，刚才这几趟你怎么排？", "rank", chat)
    assert comparison["live_flight_checkout"]["id"] == ident
    assert comparison["live_flight_checkout"]["fare_comparison"]["state"] == "compared"
    model.next_calls = [("review_current_offer", {"category": "flight", "action": "inspect", "number": 1})]
    pick = "靠上那趟，麻烦核一核价钱"
    selected = send(c, pick, "check", chat)
    assert selected["live_flight_checkout"]["state"] == "review"
    assert send(c, pick, "check", chat)["history_ids"] == selected["history_ids"]
    history = c.get("/api/assistant/continuity").json()["turns"]
    assert [item["body"] for item in history if item["role"] == "user"] == [
        "帮我查测试机票", request, "时间跟钱都算上，刚才这几趟你怎么排？", pick,
    ]
    assert history[-1]["flightReview"] == {"chat": chat, "id": ident}
    assert history[-1]["id"] == selected["history_ids"][1]
    assert not any(word in json.dumps(history) for word in ("testsearch", "4242", "John Doe"))
    assert not runtime.home_history.provider_turns({"kind": "owner", "session": c.cookies[COOKIE]}, "text")
    other = TestClient(c.app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    other.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    replay = other.get("/api/assistant/continuity").json()["turns"]
    assert replay[-2]["body"] == pick and not any("flightReview" in turn for turn in replay)
    assert other.get(PATH + ident, params={"conversation_id": chat}).status_code == 404
    assert not air.orders and not merchant.writes


@pytest.mark.parametrize("request_test", ["用测试卡", "那我们走一遍测试", "use the sandbox"])
def test_retired_supplier_cannot_search_or_reconnect_and_sandbox_stays_explicit(tmp_path, monkeypatch, request_test):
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
    assert not view["choices"] and view["reason"] == "FLIGHT_NUITEE_PRODUCTION_KEY_REQUIRED"
    assert "实时票价还没接通" in incoming["message"] and "生产密钥" not in incoming["message"]
    assert view["test_search_available"] and "走一遍测试" in incoming["message"]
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
    sandbox = send(c, request_test, "explicit-sandbox", chat_id)["live_flight_checkout"]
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
