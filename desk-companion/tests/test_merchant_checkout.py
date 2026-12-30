"""Ordinary owner flow with a real SQLite store and a replaceable merchant boundary."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import httpx
import pytest

from fastapi.testclient import TestClient
from desk.app import create_app
from desk.store import DomainError
from session_protocol_fixture import install_session_protocol
from test_market_flight_conversation import send
from test_nuitee_card import NOW

MESSAGE = "我想用 WooCommerce 测试店买两件白色 XL 的 T 恤"
SPEC = {"product": "T-shirt", "color": "white", "size": "XL", "quantity": 2, "test_only": True}
PATH = "/api/assistant/site-offers/"


class Shop:
    amount = 15800
    writes = 0
    unknown = False

    def binding(self):
        return "first-store"

    def offers(self, query, binding):
        assert query.quantity == 2 and binding == self.binding()
        return [
            dict(
                title="Cotton T-shirt",
                seller="WooCommerce",
                product=5,
                total_minor=self.amount,
                unit_minor=self.amount // 2,
                currency="HKD",
                units=2,
                sku="DEMO-W-XL",
            )
        ]

    def recheck(self, query, offer, binding):
        return self.offers(query, binding)[0]

    def submit(self, row, guard):
        guard()
        self.writes += 1
        self.paid = row["reference"]
        if self.unknown:
            raise httpx.ReadTimeout("lost")

    def receipt(self, row):
        if self.unknown:
            raise DomainError("SITE_UNVERIFIED")
        assert row["reference"] == self.paid
        return {"number": "51", "paid": True}


def login(app):
    c = TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    c.post("/api/session", json=dict(username="owner", password="fixture")).raise_for_status()
    return c


def setup(tmp_path):
    app = create_app(
        tmp_path, password="fixture", scheduler=False, connector_configs=(), clock=lambda: NOW
    )
    rt = app.state.runtime
    remote = install_session_protocol(rt)
    remote.next_calls = [("merchant_search", SPEC)]
    shop = rt.site_offers.providers["woo"] = Shop()
    c = login(app)
    reply = send(c, MESSAGE, "initial")
    ref = reply["site_review"]["id"]
    url = PATH + ref
    data = {
        "conversation_id": reply["conversation_id"],
        "version": 1,
        "number": 1,
        "action": "review",
    }
    assert not shop.writes
    assert c.post(url, json=data).json()["state"] == "review"
    approval = {
        "conversation_id": data["conversation_id"],
        "version": 2,
        "action": "confirm",
        "total_minor": 15800,
        "currency": "HKD",
        "confirm_demo": True,
    }
    return app, c, shop, url, approval


def test_confirmation_scope_and_repricing(tmp_path):
    app, c, s, url, a = setup(tmp_path)
    other = login(app)
    assert other.post(url, json=a).status_code == 404
    assert other.get(url, params={"conversation_id": a["conversation_id"]}).status_code == 404
    for wrong in [
        {"total_minor": 0},
        {"currency": "USD"},
        {"total_minor": 7900},
        {"version": 1},
        {"confirm_demo": False},
        {"confirm_demo": 1},
        {"conversation_id": "wrong"},
    ]:
        assert c.post(url, json=a | wrong).status_code >= 400
    s.amount = 15000
    again = c.post(url, json=a).json()
    assert (
        again["state"] == "review"
        and again["changed"]
        and again["selected"]["total_minor"] == 15000
    )
    assert c.post(url, json=a).status_code == 409 and not s.writes
    confirmed = c.post(url, json=a | {"version": again["version"], "total_minor": 15000}).json()
    assert (
        confirmed["state"] == "confirmed"
        and confirmed["receipt"]["number"] == "51"
        and s.writes == 1
    )
    assert c.post(url, json=a).status_code == 409 and s.writes == 1
    assert send(c, MESSAGE, "initial")["site_review"]["state"] == "confirmed"


def test_lost_ack_is_read_only_after_server_restart(tmp_path):
    app, c, s, url, a = setup(tmp_path)
    s.unknown = True
    result = c.post(url, json=a).json()
    assert result["state"] == "unverified" and not result.get("receipt") and s.writes == 1
    next_app = create_app(
        tmp_path, password="fixture", scheduler=False, connector_configs=(), clock=lambda: NOW
    )
    fresh = TestClient(next_app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    fresh.cookies.update(c.cookies)
    next_app.state.runtime.site_offers.providers["woo"] = s
    assert fresh.post(url, json=a).status_code == 409
    s.unknown = False
    check = {
        "conversation_id": a["conversation_id"],
        "version": result["version"],
        "action": "check",
    }
    assert fresh.post(url, json=check).json()["receipt"] == {"number": "51", "paid": True}
    assert s.writes == 1


def test_restart_recovers_only_the_original_login_pending_card_for_dismissal(tmp_path):
    _, c, s, url, approval = setup(tmp_path)
    app = create_app(
        tmp_path, password="fixture", scheduler=False, connector_configs=(), clock=lambda: NOW
    )
    app.state.runtime.site_offers.providers["woo"] = s
    fresh = TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    fresh.cookies.update(c.cookies)
    chat = approval["conversation_id"]
    assert (
        login(app)
        .post(
            "/api/assistant/messages",
            json={"message": "取消这次", "conversation_id": chat, "language": "zh"},
            headers={"X-Operation-Id": "other-user"},
        )
        .status_code
        == 404
    )
    assert fresh.get(url, params={"conversation_id": chat}).json()["state"] == "review"
    reply = send(fresh, "不要了", "withdraw-after-restart", chat)
    assert "没有提交" in reply["message"]
    assert fresh.get(url, params={"conversation_id": chat}).json()["state"] == "declined"
    assert fresh.post(url, json=approval).status_code == 409 and not s.writes


def test_two_concurrent_confirmations_share_one_claim(tmp_path):
    app, c, s, url, a = setup(tmp_path)
    gate = threading.Barrier(2, timeout=5)
    original = s.recheck

    def both(*args):
        gate.wait()
        return original(*args)

    s.recheck = both
    with ThreadPoolExecutor(2) as workers:
        results = list(workers.map(lambda _: c.post(url, json=a).status_code, range(2)))
    assert sorted(results) == [200, 409] and s.writes == 1


def test_expiry_and_logout_while_rechecking(tmp_path):
    app, c, s, url, a = setup(tmp_path)
    app.state.store.clock = lambda: NOW + timedelta(hours=1)
    assert c.post(url, json=a).status_code == 409
    app.state.store.clock = lambda: NOW

    def revoked(query, offer, binding):
        app.state.store.logout(c.cookies["desk_companion_session"])
        return offer

    s.recheck = revoked
    assert c.post(url, json=a).status_code == 403 and not s.writes


def test_revised_basket_invalidates_open_card_on_original_tab(tmp_path):
    app, c, shop, url, a = setup(tmp_path)
    query = "换另一款，改用 Amazon 看白色 T 恤"
    rt = app.state.runtime
    model = install_session_protocol(rt)
    model.next_calls = [("merchant_search", {"product": "T-shirt", "quantity": 2})]
    rt.site_offers.public.transport = httpx.MockTransport(lambda r: httpx.Response(403))
    result = send(c, query, "change", a["conversation_id"])
    assert result.get("site_review", {}).get("source") == "amazon"
    assert c.post(url, json=a).status_code == 409
    assert not shop.writes


@pytest.mark.parametrize(
    "words, state",
    [
        ("不要了", "declined"),
        ("取消这次", "declined"),
        ("never mind", "declined"),
        ("换成 M 码，别选之前的了", "expired"),
        ("改用 Shopify 查同款", "expired"),
        ("改成三件", "expired"),
        ("购买记录", "review"),
        ("你是谁", "review"),
    ],
)
def test_previous_checkout_stops_after_even_an_unfinished_edit(tmp_path, words, state):
    app, c, shop, url, approval = setup(tmp_path)
    provider = install_session_protocol(app.state.runtime)
    provider.next_calls = []
    provider.final = "Please clarify."
    reply = send(c, words, "different-item", approval["conversation_id"])
    view = c.get(url, params={"conversation_id": approval["conversation_id"]}).json()
    assert view["state"] == state
    if state == "expired":
        assert view["issue"] == "replaced"
    if state != "review":
        assert c.post(url, json=approval).status_code == 409
    if state == "declined":
        assert not provider.creations and "没有提交" in reply["message"]
    if words == "购买记录":
        assert reply["kind"] == "purchase_history"
    assert not shop.writes


def test_rejecting_other_colours_keeps_the_test_store_and_two_units(tmp_path):
    app, c, shop, url, approval = setup(tmp_path)
    model = install_session_protocol(app.state.runtime)
    model.next_calls = [("merchant_search", {"product": "T-shirt", "size": "XL", "color": "white"})]
    result = send(
        c, "要 XL 码，纯白色的，别的颜色就不用了。", "only-white", approval["conversation_id"]
    )
    card = result["site_review"]
    assert card["source"] == "woo" and card["query"]["quantity"] == 2
    assert not card["unit_only"] and card["offers"][0]["total_minor"] == 15800
    assert c.post(url, json=approval).status_code == 409 and not shop.writes


def test_dismiss_cannot_cancel_or_hide_an_order_already_submitted(tmp_path):
    app, c, shop, url, approval = setup(tmp_path)
    assert c.post(url, json=approval).json()["state"] == "confirmed"
    provider = install_session_protocol(app.state.runtime)
    provider.next_calls = []
    provider.final = "Check purchase history."
    reply = send(c, "不要了", "after-submit", approval["conversation_id"])
    assert "没有提交" not in reply["message"]
    assert c.get(url, params={"conversation_id": approval["conversation_id"]}).json()["receipt"][
        "paid"
    ]
    assert shop.writes == 1


def test_receipt_visible_on_same_shared_owner_without_confirmation_authority(tmp_path):
    app, c, s, url, a = setup(tmp_path)
    app.state.runtime.shared_desk = object()
    other = login(app)
    assert other.post(url, json=a).status_code == 404
    root = "/api/assistant/purchases"
    assert other.get(root).json()["purchases"] == []
    assert c.post(url, json=a).json()["state"] == "confirmed"
    (receipt,) = other.get(root + "?kind=shop").json()["purchases"]
    assert receipt["source"] == "woo_demo" and receipt["status"] == "woo_simulated"
    path = root + "/woo_demo/" + receipt["id"] + "?verify=true"
    assert other.get(path).json()["merchant_order"] == "51" and s.writes == 1
    assert other.get(root + "?kind=hotels").json()["purchases"] == []
    assert other.get(path.replace("/woo_demo/", "/mews_demo/")).status_code == 404
    assert other.post(url, json=a).status_code == 404
    assert s.writes == 1


def test_typed_selection_after_list_gets_only_the_hold_for_review(tmp_path):
    app = create_app(
        tmp_path, password="fixture", scheduler=False, connector_configs=(), clock=lambda: NOW
    )
    rt = app.state.runtime
    remote = install_session_protocol(rt)
    remote.next_calls = [("merchant_search", SPEC)]
    shop = rt.site_offers.providers["woo"] = Shop()
    c = login(app)
    quote = send(c, MESSAGE, "list")
    chat = quote["conversation_id"]
    review = send(c, "帮我买第一件吧", "pick", chat)
    assert review["site_review"]["id"] == quote["site_review"]["id"]
    assert review["site_review"]["state"] == "review" and not shop.writes
    again = send(c, "确认购买", "talk", chat)
    assert again["site_review"]["state"] == "review" and not shop.writes
    assert len(remote.creations) == 1
