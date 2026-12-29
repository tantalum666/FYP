"""Proof by two independent authenticated browsers, not by copying session cookies."""

from concurrent.futures import ThreadPoolExecutor
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import COOKIE, create_app
from desk.shared_desk import SharedDesk
from test_classroom_flight import agency  # noqa: F401
from test_shopify_catalogue import catalog, original, send  # noqa: F401
from test_shopify_development import ACCOUNT, Shopify, DevStore, dev  # noqa: F401

ROOT = "https://testserver"
CARD = "https://testserver:9444"
ORDERS = "/api/assistant/purchases"
RESUME = ORDERS + "/resume"
HEADERS = {"X-Desk-Request": "1"}
LOGIN = {"username": "owner", "password": "fixture"}


def login(app):
    client = TestClient(app, base_url=ROOT, headers=HEADERS)
    client.post("/api/session", json=LOGIN).raise_for_status()
    return client


def configure(monkeypatch):
    for key, value in (
        ("NATIVE_CLIENTS", "1"),
        ("SHARED_SERVICE", "1"),
        ("PUBLIC_ORIGIN", ROOT),
        ("TEST_CARD_ORIGIN", CARD),
    ):
        monkeypatch.setenv("DESK_" + key, value)


def test_shared_service_tls_hosts_and_card_cannot_bootstrap_owner(monkeypatch, tmp_path):
    configure(monkeypatch)
    app = create_app(tmp_path, scheduler=False, password="fixture")
    guest = TestClient(app, base_url=ROOT, headers=HEADERS)
    mode = guest.get("/api/session-mode").json()
    assert mode["shared_service"] and not mode["signed_in"] and mode["test_card_origin"] == CARD
    assert guest.post("/api/session/connect").status_code == 403
    assert guest.get(ORDERS).status_code == 401
    for base in ["https://testserver:9443", "https://127.0.0.1", "http://testserver", CARD]:
        assert guest.post(base + "/api/session", json=LOGIN).status_code == 404
    for origin in [CARD, "http://localhost:8831", "https://testserver.malicious.example"]:
        assert guest.post("/api/session", json=LOGIN, headers={"Origin": origin}).status_code == 403
    c = login(app)
    assert c.get("/api/session-mode").json()["signed_in"]
    assert c.get("/api/workspace", headers={"Origin": "capacitor://localhost"}).status_code == 200
    assert c.get(CARD + "/api/workspace").status_code == 404
    assert c.get(CARD + "/api/session").status_code == 404
    assert c.get("/nuitee-sandbox-card.html").status_code != 200
    assert c.post(CARD + "/nuitee-sandbox-card.html").status_code == 404
    assert c.delete("/api/session").is_success
    assert not c.get("/api/session-mode").json()["signed_in"]


@pytest.mark.parametrize(
    "origin",
    [
        ROOT,
        "https://a.example:443",
        "https://localhost:8000",
        "http://a.example",
        "https://u:p@a.example",
        "https://a.example/path",
        "https://a.example#foo",
        "https://evil.example\nX-Test: 1",
    ],
)
def test_card_config_is_distinct_and_canonical(monkeypatch, origin):
    configure(monkeypatch)
    monkeypatch.setenv("DESK_TEST_CARD_ORIGIN", origin)
    with pytest.raises(ValueError):
        SharedDesk.configured()


@pytest.fixture
def enabled(monkeypatch):
    configure(monkeypatch)


def claim(item):
    return {k: item[k] for k in ("id", "source", "version")}


def test_rejected_test_merchant_retires_the_pending_handoff(enabled, agency, monkeypatch):  # noqa: F811
    from desk.store import DomainError

    original, path, approval, air, merchant, _ = agency
    phone = login(original.app)
    item, = phone.get(ORDERS).json()["reviews"]

    def expired():
        raise DomainError("SHOP_TEST_ENROLMENT_EXPIRED", 503)

    monkeypatch.setattr(merchant, "stripe", expired)
    reply = original.post(path + "/agency-test-purchase", json=approval)
    assert reply.status_code == 503
    assert not phone.get(ORDERS).json()["reviews"]
    assert phone.post(RESUME, json=claim(item)).status_code == 409
    assert not merchant.writes and not air.prebooks and not air.orders


def test_flight_handoff_revokes_stale_form_and_shares_only_readback(enabled, agency):  # noqa: F811
    original_client, path, approval, air, merchant, connect = agency
    phone = login(original_client.app)
    assert original_client.cookies[COOKIE] != phone.cookies[COOKIE]
    result = phone.get(ORDERS).json()
    (item,) = result["reviews"]
    assert item["amount_minor"] == 120000 and not result["purchases"]
    assert approval["conversation_id"] not in json.dumps(result)
    assert "account_version" not in json.dumps(result)
    assert not phone.get(ORDERS + "?kind=hotels").json()["reviews"]
    req = claim(item)
    assert phone.post(RESUME, json={**req, "confirm_purchase": True}).status_code == 422
    moved = phone.post(RESUME, json=req)
    assert moved.is_success, moved.text
    new = moved.json()
    assert new["chat"] != approval["conversation_id"] and new["version"] > item["version"]
    assert phone.post(RESUME, json=req).json() == new
    assert original_client.post(RESUME, json=req).status_code == 409
    assert original_client.post(path + "/agency-test-purchase", json=approval).status_code in (
        404,
        409,
    )
    assert not merchant.writes and not air.orders
    current = {**approval, "conversation_id": new["chat"], "version": new["version"]}
    assert (
        phone.post(path + "/agency-test-purchase", json={**current, "amount_minor": 19}).status_code
        == 409
    )
    assert not air.orders and not merchant.writes
    confirmed = phone.post(path + "/agency-test-purchase", json=current)
    assert confirmed.json()["state"] == "completed", confirmed.text
    assert phone.post(RESUME, json=req).status_code == 409
    other, _ = connect()
    other.post("/api/session", json=LOGIN).raise_for_status()
    listing = other.get(ORDERS).json()
    assert not listing["reviews"] and listing["purchases"][0]["status"] == "ticketed"
    proof = other.get(ORDERS + "/air/" + item["id"] + "?verify=true").json()
    assert proof["charged_minor"] == 120000 and proof["ticket_numbers"] == ["9990000000001"]
    assert "review_conversation" not in proof and "card_session" not in proof
    assert len(merchant.writes) == 3 and air.orders == ["original"]


def test_two_devices_do_not_both_claim_or_charge(enabled, agency):  # noqa: F811
    c, _, _, air, merchant, _ = agency
    a, b = login(c.app), login(c.app)
    req = claim(a.get(ORDERS).json()["reviews"][0])
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda client: client.post(RESUME, json=req), (a, b)))
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert not air.orders and not merchant.writes


@pytest.mark.parametrize(
    "gate", ["privacy", "forgotten", "expiry", "epoch", "wrong_account", "logout"]
)
def test_stale_claim_never_moves_funds(enabled, agency, gate):  # noqa: F811
    c, _, _, air, merchant, _ = agency
    phone = login(c.app)
    req = claim(phone.get(ORDERS).json()["reviews"][0])
    runtime = c.app.state.runtime
    if gate == "logout":
        phone.delete("/api/session").raise_for_status()
    elif gate == "wrong_account":
        runtime.live_flight_checkouts.nuitee.keys = None
    else:
        with runtime.store.connection(write=True) as db:
            if gate == "privacy":
                db.execute("UPDATE settings SET data=json_set(data,'$.hide_private',json('true'))")
            elif gate == "forgotten":
                db.execute("UPDATE live_flight_checkouts SET chat=''")
            elif gate == "expiry":
                db.execute(
                    "UPDATE live_flight_checkouts SET data=json_set(data,'$.expires','2001-01-01T00:00:00Z')"
                )
            elif gate == "epoch":
                runtime.personal_context.invalidate(db)
    assert phone.post(RESUME, json=req).status_code in (401, 403, 409)
    assert not air.orders and not merchant.writes


def test_checked_development_draft_moves_without_recreating_it(dev):  # noqa: F811
    client, rt, _, shop, path, scope, body = dev
    rt.shared_desk = SharedDesk(ROOT, CARD, True)
    order = client.post(path, json=body, params=scope, headers=HEADERS)
    assert order.is_success and len(shop.writes) == 1
    other = login(client.app)
    rows = other.get(ORDERS).json()["purchases"]
    assert len(rows) == 1 and "invoice" not in json.dumps(rows)
    detail = ORDERS + "/shopify/" + rows[0]["id"]
    assert (
        other.get(detail + "?verify=true").json()["test_checkout_url"] == shop.draft["invoiceUrl"]
    )
    shop.pay()
    assert other.get(detail + "?verify=true").json()["status"] == "shopify_test_paid"
    assert client.get(detail).json()["merchant_order"] == "#1034"
    assert len(shop.writes) == 1


@pytest.mark.parametrize(
    "phrase",
    [
        "第一个，要两件，用 Shopify 开发店模拟付款。",
        "模拟付款就选第一款",
        "Test checkout for option 1",
    ],
)
def test_position_and_test_mode_in_one_request(catalog, phrase):  # noqa: F811
    c, rt, provider, model = catalog
    rt.shop_orders.shopify_only = True
    shop = Shopify()
    rt.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(shop.handle))
    _, root, scope = original(c, {"query": "notebook", "quantity": 2})
    result = send(c, "combined-test", phrase, **scope).json()
    assert result["catalog_handle"]["show_test"] and not model.creations
    view = c.get(root, params=scope).json()
    assert view["query"]["test_checkout"] and view["checked_offer"]["number"] == 1
    assert not view["checked_offer"]["guest_checkout_available"]
    assert not shop.writes and [n for n, _ in provider.calls].count("get_product") == 1


def test_shared_mics_keep_owner_consent_and_independent_streams(enabled, tmp_path):
    import asyncio
    from desk.store import DomainError
    from test_wake_listening import Detector, Socket

    app = create_app(tmp_path, password="fixture", scheduler=False)
    rt = app.state.runtime
    rt.wake.available = lambda: True
    rt.wake.detector_factory = Detector
    first, second = login(app), login(app)
    route = "/api/wake/tickets"
    assert first.post(route, json={}).status_code == 403
    assert first.post(route, json={"share_audio": True}).status_code == 403
    headers = {"X-Desk-Wake-Audio": "this-page"}
    a = rt.wake.consume(first.post(route, json={}, headers=headers).json()["ticket"])
    assert first.post(route, json={}, headers=headers).status_code == 409
    b = rt.wake.consume(second.post(route, json={}, headers=headers).json()["ticket"])
    assert a[0] != b[0] and rt.wake.snapshot()["shared"]
    entry = {"type": "websocket.receive", "bytes": bytes(1280)}
    end = {"type": "websocket.disconnect"}
    mic1 = Socket([entry, end])
    mic2 = Socket([entry, entry, end])
    asyncio.run(rt.wake.listen(mic1, *a))
    assert [i["type"] for i in mic1.sent] == ["ready"]
    assert rt.wake.snapshot()["active"] and len(rt.wake.listeners) == 1
    rt.voice.config.valid = lambda: True
    # A second device waiting for the wake word does not lock the owner's call slot.
    issued = rt.voice.ticket(a[1])
    rt.voice.consume(issued["ticket"])
    with pytest.raises(DomainError):
        rt.voice.ticket(b[1])
    asyncio.run(rt.wake.listen(mic2, *b))
    assert [i["type"] for i in mic2.sent] == ["ready"] and not rt.wake.listeners
    rt.voice.active = False
    late = second.post(route, json={}, headers=headers).json()["ticket"]
    second.delete("/api/session").raise_for_status()
    with pytest.raises(DomainError):
        rt.wake.consume(late)


def test_public_payment_document_bound_to_exact_parent_and_no_other_paths(tmp_path):
    from starlette.requests import Request
    from desk.flight_booking import card_frame

    (tmp_path / card_frame.FRAME).write_text('<html lang="en"><body></body></html>')

    def read(path, native):
        request = Request(
            {
                "type": "http",
                "scheme": "https",
                "server": ("testserver", 9444),
                "path": path,
                "query_string": b"parent=https://untrusted.invalid",
                "method": "GET",
                "headers": [(b"host", b"testserver:9444")],
            }
        )
        return card_frame.hosted_response(request, tmp_path, SharedDesk(ROOT, CARD, native))

    assert read("/api/session", True).status_code == 404
    page = read("/" + card_frame.FRAME, False)
    assert b'data-parents="https://testserver"' in page.body
    assert b'data-frame="https://testserver:9444"' in page.body
    assert "frame-ancestors https://testserver" in page.headers["Content-Security-Policy"]
    assert b"untrusted" not in page.body and b"capacitor" not in page.body
    assert b"capacitor://localhost" in read("/" + card_frame.FRAME, True).body


def test_expiry_keeps_approved_merchant_bound_and_offers_new_authorization_only(enabled, agency):  # noqa: F811
    from desk.flight_booking.market_search import checkout_seller

    c, path, approved, air, merchant, _ = agency
    service = c.app.state.runtime.live_flight_checkouts
    assert service.test_purchase_available
    service.test_merchant_expires = service.store.clock().date()
    assert not service.test_purchase_available
    assert checkout_seller(
        "测试机票",
        None,
        enrolled=service.test_purchase_available,
        live_provider="nuitee_production",
    ) == ("nuitee_sandbox", False)
    assert checkout_seller(
        "查真实票价",
        None,
        enrolled=service.test_purchase_available,
        live_provider="nuitee_production",
    ) == ("nuitee_production", False)
    assert not login(c.app).get(ORDERS).json()["reviews"]
    stopped = c.post(path + "/agency-test-purchase", json=approved)
    assert (
        stopped.status_code == 409
        and stopped.json()["error"]["code"] == "SHOP_TEST_ENROLMENT_EXPIRED"
    )
    assert not merchant.writes and not air.orders


def test_explicit_quantity_keeps_seller_and_does_not_extend_offer_or_submit(catalog):  # noqa: F811
    c, rt, provider, model = catalog
    rt.shop_orders.shopify_only = True
    shop = Shopify()
    rt.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(shop.handle))
    reply, root, scope = original(c, {"query": "notebook", "max_total_minor": 6000})
    following = send(c, "two-select", "第一个，要两件，模拟付款", **scope).json()
    handle = following["catalog_handle"]
    assert handle["expires"] == reply["catalog_handle"]["expires"]
    assert handle["token"] != reply["catalog_handle"]["token"] and handle["show_test"]
    assert c.get(root, params=scope).status_code in (404, 410)
    new_root = "/api/assistant/shopify-catalog/" + handle["token"]
    selection = c.get(new_root, params=scope).json()
    assert selection["query"]["quantity"] == 2 and selection["query"]["max_total_minor"] == 6000
    assert selection["checked_offer"]["test_checkout_available"]
    assert [n for n, _ in provider.calls] == ["search_catalog", "get_product"]
    assert not shop.writes and not model.creations
    large = send(c, "larger", "模拟付款，第一款买三件", **scope).json()
    assert not large["catalog_handle"].get("show_test")
    assert not shop.writes


def test_restarting_changes_chat_identity_without_retiring_durable_login(enabled, tmp_path):
    one = create_app(tmp_path, password="fixture", scheduler=False)
    c = login(one)
    first = c.get("/api/workspace").json()
    assert first["chat_instance"] and COOKIE not in first["chat_instance"]
    assert c.get("/api/workspace").json()["chat_instance"] == first["chat_instance"]
    next_app = create_app(tmp_path, password="fixture", scheduler=False)
    after = TestClient(next_app, base_url=ROOT)
    after.cookies.update(c.cookies)
    assert after.get("/api/session-mode").json()["signed_in"]
    assert after.get("/api/workspace").json()["chat_instance"] != first["chat_instance"]


def test_name_handoff_is_page_opted_single_use_and_never_starts_a_call(enabled, tmp_path):
    import asyncio
    from desk.store import DomainError
    from test_wake_listening import Detector, Socket

    app = create_app(tmp_path, password="fixture", scheduler=False)
    rt = app.state.runtime
    rt.wake.available = lambda: True
    rt.wake.detector_factory = Detector
    rt.voice.config.provider = "openai_live"
    rt.voice.config.valid = lambda: True
    rt.voice.settings.wake_audio = lambda selected, lang, model: (
        b"one-greeting" if lang == "zh" else None
    )
    owner = {"kind": "owner", "id": "owner", "session": rt.store.create_owner_session()}
    frame = {"type": "websocket.receive", "bytes": bytes(1280)}

    def detect(lang):
        pair = rt.wake.consume(rt.wake.ticket(owner, share_audio=True)["ticket"])
        socket = Socket([frame, frame])
        asyncio.run(rt.wake.listen(socket, *pair, language=lang))
        assert "voice_ticket" not in socket.sent[0] and socket.sent[-1]["type"] == "wake"
        assert not rt.voice.active and not rt.wake.listeners
        return socket.sent[-1]

    assert "voice_ticket" not in detect(None)
    assert not rt.voice.tickets
    packet = detect("zh")
    assert packet["cue"] == "b25lLWdyZWV0aW5n"
    assert rt.voice.consume(packet["voice_ticket"]) == owner
    rt.voice.active = False
    with pytest.raises(DomainError):
        rt.voice.consume(packet["voice_ticket"])
    late = detect("en")
    assert "cue" not in late
    rt.store.logout(owner["session"])
    with pytest.raises(DomainError):
        rt.voice.consume(late["voice_ticket"])


@pytest.mark.parametrize("lost", ["closed", "logged_out"])
def test_shared_name_has_one_greeting_and_an_abandoned_claim_releases(enabled, tmp_path, lost):
    from desk.store import DomainError

    rt = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    rt.voice.config.provider = "openai_live"
    rt.voice.config.valid = lambda: True
    rt.voice.settings.wake_audio = lambda *args: b"test-cue"
    owners = [{"kind": "owner", "id": "owner", "session": rt.store.create_owner_session()}
              for _ in range(2)]
    with ThreadPoolExecutor(2) as pool:
        replies = list(pool.map(lambda p: rt.wake._handoff(p, "zh"), owners))
    assert sum(bool(r and r.get("cue")) for r in replies) == 1
    assert len(rt.voice.tickets) == 1 and not rt.voice.active
    winner = 0 if replies[0] else 1
    token = replies[winner]["voice_ticket"]
    if lost == "closed":
        rt.voice.wake_handoff = (rt.voice.wake_handoff[0], 0)
    else:
        rt.store.logout(owners[winner]["session"])
    other = owners[1 - winner]
    replacement = rt.wake._handoff(other, "zh")
    assert replacement and replacement["voice_ticket"] != token
    with pytest.raises(DomainError):
        rt.voice.consume(token)
    assert rt.voice.consume(replacement["voice_ticket"]) == other
    assert not rt.voice.tickets and rt.voice.active


def test_hotel_stale_initiator_blocked_and_lost_card_step_cannot_move_again(enabled, tmp_path):
    from datetime import timedelta
    from desk.calendar import iso

    app = create_app(tmp_path, scheduler=False, password="fixture")
    a, b = login(app), login(app)
    runtime = app.state.runtime
    service = runtime.hotel_checkouts
    service.card.keys = {"private": "sand_" + "h" * 21, "public": "pk_test_" + "y" * 21}
    principal = {"kind": "owner", "session": a.cookies[COOKIE]}
    chat = runtime.voice.conversations.open(principal, "fixture")
    room = {"name": "City Inn", "room": "Twin", "amount_minor": 15800}
    row = service.insert(
        {
            "stay": {"adults": 1, "checkin": "2031-02-01", "checkout": "2031-02-02"},
            "options": [room],
            "selected": 1,
            "quote": room,
            "payment_session": service.card.seal({"secret": "pi_demo_secret_private"}),
            "account_version": service.card.account()["version"],
            "expires": iso(runtime.store.clock() + timedelta(minutes=3)),
        },
        "review-only",
        principal,
        chat,
        state="review",
    )
    service._intent = lambda row: {"status": "requires_payment_method"}
    current = b.get(ORDERS).json()
    assert len(current["reviews"]) == 1 and not current["purchases"]
    item = current["reviews"][0]
    assert item["label"] == "City Inn" and "payment_session" not in json.dumps(current)
    moved = b.post(RESUME, json=claim(item)).json()
    path = "/api/assistant/hotel-checkouts/" + row["id"] + "/test-card"
    approval = {
        "amount_minor": 15800,
        "version": row["version"],
        "conversation_id": chat.id,
        "currency": "HKD",
        "confirm_purchase": True,
    }
    assert a.post(path, json=approval).status_code == 404
    assert b.post(path, json={**approval, "conversation_id": moved["chat"]}).status_code == 409
    pending = b.post(
        path, json={**approval, "conversation_id": moved["chat"], "version": moved["version"]}
    )
    assert pending.json()["view"]["state"] == "card_pending"
    assert a.post(RESUME, json={**claim(item), "version": moved["version"] + 1}).status_code == 409
    other = login(app)
    fresh = other.get(ORDERS).json()
    assert fresh["reviews"] == [] and "pi_demo" not in json.dumps(fresh)
    (record,) = fresh["purchases"]
    assert record["status"] == "payment_unconfirmed" and not record["can_verify"]
    assert not record["charged_minor"]
    assert other.get(ORDERS + "/hotel/" + item["id"] + "?verify=true").status_code == 409
    assert b.get(ORDERS).json()["purchases"] == fresh["purchases"]
