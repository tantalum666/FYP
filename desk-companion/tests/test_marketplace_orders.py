"""Checkout through the public conversation and owner API with the Zinc HTTP boundary replaced."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import timedelta
import json
import threading
from uuid import uuid4, UUID

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import create_app
from desk.store import DomainError
from desk.merchant_sites import zinc_test as zinc
from desk.merchant_sites.marketplace import Listing, listing
from desk.merchant_sites.market_search import listings
from session_protocol_fixture import install_session_protocol
from test_market_flight_conversation import send
from test_marketplace_links import ASIN, EBAY, INDEX, SHOPEE, search_response
from test_merchant_checkout import PATH, login
from test_nuitee_card import NOW

PROMPT = "用 eBay 演练买一个 128GB U盘"
ALT = "https://www.ebay.com/itm/234567890123"


class Sandbox:
    lost = False
    unavailable = False
    pending = False
    claimed = False
    barrier = None
    approval = None

    def __init__(self):
        self.posts = []
        self.reads = []
        self.orders = {}

    def order(self, p):
        (product,) = p["products"]
        ident, item, shipment = (str(uuid4()) for _ in range(3))
        return dict(
            id=ident,
            status="order_placed",
            max_price=2500,
            metadata=p["metadata"],
            shipping_address=p["shipping_address"],
            items=[dict(id=item, **product, status="delivered", tracking_number_ids=[shipment])],
            tracking_numbers=[dict(id=shipment, status="delivered", order_item_ids=[item])],
            payment=dict(
                mode="card",
                simulated=True,
                state="authorized",
                authorized_cents=2709,
                fee_cents=100,
                stripe_fee_cents=109,
                captured_cents=None,
            ),
            merchant_order_ids=["TEST-7"],
            job_result=dict(
                success=True,
                merchant_order_ids=[{"merchant_order_id": "TEST-7"}],
                price_components=dict(
                    total=2400,
                    currency="USD",
                    payment_currency="USD",
                    subtotal=1656,
                    shipping=599,
                    fees=0,
                    tax=145,
                    discount=0,
                    converted_payment_total=2400,
                ),
            ),
        )

    def handle(self, r):
        assert r.url.host == "api.zinc.com" and r.url.scheme == "https"
        assert r.headers["Authorization"] == "Bearer zn_test_" + "z" * 44
        if r.method == "POST":
            self.posts.append(r)
            payload = json.loads(r.content)
            assert r.url.path == "/orders" and payload["payment"] == {"mode": "card"}
            assert r.headers["Idempotency-Key"] == payload["idempotency_key"]
            assert UUID(payload["idempotency_key"]).hex == payload["metadata"]["alice_test"]
            assert payload["max_price"] == 2500
            assert payload["shipping_address"] == zinc.EXAMPLE_SHIPPING
            assert set(payload) == {
                "payment",
                "products",
                "shipping_address",
                "max_price",
                "metadata",
                "idempotency_key",
            }
            data = self.order(payload)
            self.orders[data["id"]] = data
            if self.lost:
                raise httpx.ReadTimeout("lost response")
            return httpx.Response(201, json=data)
        assert r.method == "GET"
        self.reads.append(r.url.path)
        if r.url.path == "/sandbox/status":
            if self.barrier:
                self.barrier.wait(timeout=7)
            if self.approval:
                self.approval()
            return httpx.Response(200, json={"claimed": self.claimed})
        if self.unavailable:
            raise httpx.ReadTimeout("temporarily unavailable")
        if r.url.path == "/orders":
            assert r.url.params["metadata_key"] == "alice_test" and r.url.params["limit"] == "2"
            rows = [
                o
                for o in self.orders.values()
                if o["metadata"]["alice_test"] == r.url.params["metadata_value"]
            ]
            return httpx.Response(200, json={"orders": rows, "total": len(rows)})
        order = deepcopy(self.orders[r.url.path.rsplit("/", 1)[-1]])
        if self.pending:
            order.update(status="pending", merchant_order_ids=[], job_result=None)
        return httpx.Response(200, json=order)


def harness(tmp_path, monkeypatch):
    key = tmp_path / "profile"
    key.write_text("zn_test_" + "z" * 44)
    key.chmod(0o600)
    monkeypatch.setenv("DESK_ZINC_TEST_FILE", str(key))
    monkeypatch.setenv("DESK_MARKET_WEB_SEARCH", "1")
    app = create_app(
        tmp_path / "desk",
        password="fixture",
        scheduler=False,
        connector_configs=(),
        clock=lambda: NOW,
    )
    rt = app.state.runtime
    provider = install_session_protocol(rt)
    external = Sandbox()
    rt.site_offers.providers["market_test"].transport = httpx.MockTransport(external.handle)
    provider.next_calls = [
        (
            "merchant_search",
            dict(product="USB flash drive", size="128 GB", quantity=1, test_only=True),
        )
    ]

    def web(site, market, query, key, guard):
        guard()
        urls = {"ebay": (EBAY, ALT), "amazon": (INDEX,), "shopee": (SHOPEE,)}[site]
        return listings(
            search_response(*urls, currency="SGD" if site == "shopee" else "USD"),
            site,
            market,
            query,
        )

    rt.site_offers.market_search.search = web
    return app, login(app), rt, external, provider, key


def approve(chat, view):
    offer = view["selected"]
    return dict(
        conversation_id=chat,
        action="confirm",
        total_minor=2500,
        currency="USD",
        confirm_demo=True,
        item=Listing.from_offer(offer).identity,
        units=offer["units"],
        version=view["version"],
    )


def prepare(c, task, ident):
    result = send(c, task, "ask" + ident)
    chat = result["conversation_id"]
    card = result["site_review"]
    review = send(c, "选第一个吧", "pick" + ident, chat)["site_review"]
    assert review["id"] == card["id"] and review["market_test"]
    return PATH + card["id"], approve(chat, review)


def test_voice_selection_then_text_correction_keeps_same_review(tmp_path, monkeypatch):
    import asyncio
    from desk.app import COOKIE
    from test_voice_offer_continuity import spoken

    _, c, rt, shop, _, _ = harness(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": c.cookies[COOKIE]}
    chat = None
    for words, args in [
        (
            "去 eBay 美国站找 128GB 的优盘，我要先试用测试卡",
            dict(product="USB flash drive", size="128 GB", quantity=8),
        ),
        ("呃选第一个吧", {}),
        ("两个就好", {}),
        ("换第二个吧", {}),
    ]:
        event = asyncio.run(spoken(rt, owner, chat, words, [("merchant_search", args)]))
        card = event["site_review"]
        if chat is None:
            assert card["unit_only"] and card["query"]["quantity"] == 1
            identity = card["id"]
        else:
            assert card["id"] == identity
        chat = event["conversation_id"]
    assert card["state"] == "review" and card["selected"]["units"] == 2
    assert card["item_url"] == ALT
    changed = send(c, "改成三件", "correct", chat)["site_review"]
    assert changed["id"] == identity and changed["selected"]["units"] == 3
    assert changed["item_url"] == ALT
    assert not shop.posts and not shop.reads


def test_correction_and_old_tab_cannot_submit_a_different_item(tmp_path, monkeypatch):
    app, c, rt, shop, model, key = harness(tmp_path, monkeypatch)
    url, old = prepare(c, PROMPT, "one")
    chat = old["conversation_id"]
    assert not shop.posts and not shop.reads
    pick = send(c, "我想换第二个吧", "second", chat)["site_review"]
    assert pick["item_url"] == ALT
    new = send(c, "改成两件", "amend", chat)["site_review"]
    assert new["selected"]["units"] == 2 and new["item_url"] == ALT
    assert c.post(url, json=old).status_code == 409
    assert c.post(url, json=approve(chat, pick)).status_code == 409
    assert c.post(url, json=approve(chat, new) | {"item": old["item"]}).status_code == 409
    assert not shop.posts and len(model.creations) == 1
    paid = c.post(url, json=approve(chat, new)).raise_for_status().json()
    assert (
        paid["state"] == "confirmed"
        and paid["receipt"]["paid"] is False
        and paid["receipt"]["phase"] == "delivered"
    )
    body = json.loads(shop.posts[0].content)
    assert body["products"] == [
        dict(url=ALT, quantity=2, variant=[{"label": "Size", "value": "128 GB"}])
    ]
    assert c.post(url, json=approve(chat, new)).status_code == 409
    assert len(shop.posts) == 1
    root = "/api/assistant/purchases"
    (q,) = c.get(root + "?kind=shop").json()["purchases"]
    assert (
        q["status"] == "zinc_delivered"
        and q["charged_minor"] is None
        and q["test_total"] == 2400
        and q["held_minor"] == 2709
    )
    assert c.get(root + "?kind=hotels").json()["purchases"] == []
    report = c.get(root + "/market_test/" + q["id"] + "?verify=true").raise_for_status().json()
    assert (
        report["item_url"] == ALT
        and report["test_quantity"] == 2
        and report["merchant_order"] == paid["receipt"]["number"]
    )
    assert "merchant_ref" not in str(report)
    assert len(shop.posts) == 1


@pytest.mark.parametrize("first", ["在 eBay 试着买 U盘，用测试卡", "去 eBay 找U盘"])
def test_followup_count_keeps_exact_unpriced_pick_and_no_implied_confirmation(
    tmp_path, monkeypatch, first
):
    _, c, _, shop, model, _ = harness(tmp_path, monkeypatch)
    initial = send(c, first, "first")
    chat = initial["conversation_id"]
    pick = send(c, "就要第二款吧", "pick", chat)
    if not initial["site_review"]["test_requested"]:
        pick = send(c, "用测试卡", "mode", chat)
    assert "几件" in pick["message"] and pick["site_review"]["focus"] == 2
    result = send(c, "两件", "answer", chat)["site_review"]
    assert result["id"] == initial["site_review"]["id"]
    assert result["state"] == "review" and result["item_url"] == ALT
    assert result["selected"]["units"] == 2
    assert result["listing"]["total_minor"] == result["listing"]["unit_minor"] * 2
    assert len(model.creations) == 1 and not shop.posts and not shop.reads


def test_direct_link_market_mismatch_withdraws_existing_unsubmitted_review(tmp_path, monkeypatch):
    _, c, _, shop, _, _ = harness(tmp_path, monkeypatch)
    path, old = prepare(c, PROMPT, "one")
    chat = old["conversation_id"]
    wrong = send(c, "用 eBay 英国站试一个 " + EBAY, "wrong", chat)
    assert "不一致" in wrong["message"] and not wrong.get("site_review")
    assert c.post(path, json=old).status_code == 409 and not shop.posts
    valid = send(c, "测试买一个 " + EBAY.replace(".com/", ".co.uk/"), "uk", chat)
    assert valid["site_review"]["market"] == "GB"


def test_native_ebay_sandbox_never_becomes_a_live_or_zinc_listing(tmp_path, monkeypatch):
    _, c, _, shop, model, _ = harness(tmp_path, monkeypatch)
    request = send(c, "我要在 eBay 官方沙盒买东西", "native")
    chat = request["conversation_id"]
    assert "沙盒的商品链接" in request["message"]
    assert not send(c, "eBay 官方沙盒测试 " + EBAY, "live", chat).get("site_review")
    target = "https://sandbox.ebay.com/itm/Example-item/123456789012"
    typed = send(c, "查一下这个 " + target, "native-item", chat)
    view = typed["site_review"]
    assert view["native_test"] and not view["can_rehearse"] and "Zinc" not in typed["message"]
    assert view["offers"][0]["url"] == target
    follow = send(c, "用测试卡", "test-again", chat)
    assert follow["site_review"]["native_test"] and "eBay 官方沙盒" in follow["message"]
    blocked = dict(
        conversation_id=chat,
        action="test",
        version=1,
        number=1,
        units=1,
        item="ebay/US/123456789012",
    )
    assert c.post(PATH + view["id"], json=blocked).status_code == 409
    for i, link in enumerate(
        [
            target + "?token=secret",
            target.replace(".com/", ".com.evil.example/"),
            target.replace("https:", "http:"),
            target + " " + EBAY,
        ]
    ):
        assert not send(c, link, "bad" + str(i), chat).get("site_review")
    assert not model.creations and not shop.posts and not shop.reads


def test_test_request_before_choice_and_changed_quantity_on_card(tmp_path, monkeypatch):
    _, c, _, shop, model, _ = harness(tmp_path, monkeypatch)
    found = send(c, "在 eBay 找 U 盘", "public")
    chat = found["conversation_id"]
    guided = send(c, "用测试卡", "start", chat)["site_review"]
    assert guided["test_requested"] and not guided.get("focus") and guided["unit_only"]
    assert guided["id"] == found["site_review"]["id"]
    review = send(c, "第二款", "choose", chat)["site_review"]
    assert review["focus"] == 2
    body = dict(
        conversation_id=chat,
        action="test",
        number=2,
        units=4,
        version=review["version"],
        item=listing(ALT).identity,
    )
    draft = c.post(PATH + review["id"], json=body).raise_for_status().json()
    assert draft["listing"]["total_minor"] == draft["listing"]["unit_minor"] * 4
    assert draft["item_url"] == ALT and draft["selected"]["units"] == 4
    assert not shop.posts and not shop.reads and len(model.creations) == 1


def test_real_search_remains_a_handoff_until_test_is_requested(tmp_path, monkeypatch):
    _, c, rt, shop, p, _ = harness(tmp_path, monkeypatch)
    r = send(c, "在 eBay 找一个 128GB 的 U盘", "plain")
    view = r["site_review"]
    assert not view["test_requested"]  # the model cannot request a rehearsal on its own
    chat = r["conversation_id"]
    assert send(c, "选第二个吧", "select", chat)["site_review"]["focus"] == 2
    selected = send(c, "用测试卡", "demo", chat)["site_review"]
    assert selected["market_test"] and selected["item_url"] == ALT
    assert not shop.posts and not shop.reads and len(p.creations) == 1
    assert "没有提交" in send(c, "不要了", "decline", chat)["message"]
    assert c.post(PATH + view["id"], json=approve(chat, selected)).status_code == 409
    assert not shop.posts


@pytest.mark.parametrize(
    "channel,url,expected",
    [
        ("amazon", "https://amazon.com/dp/" + ASIN, "US"),
        ("ebay", EBAY, "US"),
        ("shopee", SHOPEE, "SG"),
    ],
)
def test_approved_link_is_the_only_permitted_destination(
    tmp_path, monkeypatch, channel, url, expected
):
    app, c, rt, shop, language, key = harness(tmp_path, monkeypatch)
    r = send(c, "用这个商品模拟下单，一个 " + url, "url")
    card = r["site_review"]
    assert card["source"] == channel and card["market"] == expected and not language.creations
    path = PATH + card["id"]
    item = listing(url)
    review = dict(
        conversation_id=r["conversation_id"],
        action="test",
        version=1,
        number=1,
        units=1,
        item=item.identity,
    )
    for changes in (
        {"item": "ebay/US/23456789123"},
        {"units": 2},
        {"amount": 25},
        {"version": 7},
        {"action": "confirm", "confirm_demo": True},
        {"number": 4},
        {"item": "bad/key"},
        {"units": True},
    ):
        assert c.post(path, json=review | changes).status_code >= 400
    other = login(app)
    assert other.post(path, json=review).status_code == 404
    ready = c.post(path, json=review).raise_for_status().json()
    assert ready["item_url"] == item.url
    assert not shop.posts and not shop.reads
    consent = approve(r["conversation_id"], ready)
    for changes in (
        {"units": 2},
        {"version": 1},
        {"currency": "GBP"},
        {"total_minor": 1},
        {"confirm_demo": False},
        {"confirm_demo": "yes"},
        {"item": "amazon/US/1111111111"},
    ):
        assert c.post(path, json=consent | changes).status_code >= 400
    assert not shop.posts
    rt.shared_desk = object()
    assert other.post(path, json=consent).status_code == 404
    proof = c.post(path, json=consent).raise_for_status().json()
    assert proof["receipt"]["phase"] == "delivered" and not proof["receipt"]["paid"]
    assert len(shop.posts) == 1 and json.loads(shop.posts[0].content)["products"] == [
        dict(url=item.url, quantity=1)
    ]
    assert (
        other.get("/api/assistant/purchases/market_test/" + card["id"] + "?verify=true")
        .raise_for_status()
        .json()["item_url"]
        == item.url
    )
    assert other.post(path, json=consent).status_code == 404
    assert len(shop.posts) == 1


def test_lost_post_and_read_failure_recover_by_metadata_after_restart(tmp_path, monkeypatch):
    _, c, rt, shop, _, _ = harness(tmp_path, monkeypatch)
    shop.lost = shop.unavailable = True
    path, approval = prepare(c, PROMPT, "a")
    pending = c.post(path, json=approval).raise_for_status().json()
    assert pending["state"] == "unverified" and "receipt" not in pending
    again, other = prepare(c, "在 eBay 用测试卡买一个 " + EBAY, "b")
    assert c.post(again, json=other).status_code == 409 and len(shop.posts) == 1
    replacement = create_app(
        tmp_path / "desk",
        password="fixture",
        scheduler=False,
        connector_configs=(),
        clock=lambda: NOW,
    )
    client = TestClient(replacement, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    client.cookies.update(c.cookies)
    replacement.state.runtime.site_offers.providers["market_test"].transport = httpx.MockTransport(
        shop.handle
    )
    shop.unavailable = False
    query = {
        "action": "check",
        "version": pending["version"],
        "conversation_id": approval["conversation_id"],
    }
    observed = client.post(path, json=query).raise_for_status().json()
    assert observed["state"] == "confirmed" and observed["receipt"]["number"] == next(
        iter(shop.orders)
    )
    assert len(shop.posts) == 1 and client.post(path, json=approval).status_code == 409


def test_two_tabs_can_claim_only_once_and_check_is_not_a_resubmit(tmp_path, monkeypatch):
    _, c, rt, shop, _, _ = harness(tmp_path, monkeypatch)
    path, approval = prepare(c, PROMPT, "claim")
    shop.barrier = threading.Barrier(2)
    shop.pending = True
    with ThreadPoolExecutor(2) as parallel:
        results = list(parallel.map(lambda _: c.post(path, json=approval), range(2)))
    assert sorted(r.status_code for r in results) == [200, 409] and len(shop.posts) == 1
    outcome = next(r.json() for r in results if r.is_success)
    assert outcome["state"] == "checking" and not outcome.get("receipt")
    shop.pending = False
    query = {
        "action": "check",
        "version": outcome["version"],
        "conversation_id": approval["conversation_id"],
    }
    assert c.post(path, json=query).json()["receipt"]["phase"] == "delivered"
    assert len(shop.posts) == 1


def test_index_stock_hint_limits_picker_and_followup_even_after_selection(tmp_path, monkeypatch):
    _, client, rt, shop, _, _ = harness(tmp_path, monkeypatch)

    def one_left(site, market, q, *args):
        return listings(
            search_response(EBAY, availability="Buy It Now, 1 available"), site, market, q
        )

    rt.site_offers.market_search.search = one_left
    result = send(client, "在 eBay 试买 U 盘", "oneleft")
    chat = result["conversation_id"]
    card = result["site_review"]
    url = PATH + card["id"]
    request = dict(
        conversation_id=chat,
        action="test",
        number=1,
        units=2,
        version=card["version"],
        item=listing(EBAY).identity,
    )
    assert client.post(url, json=request).status_code == 409
    draft = client.post(url, json=request | {"units": 1}).raise_for_status().json()
    reply = send(client, "改成两件", "more", chat)
    assert "数量不足" in reply["message"]
    assert client.post(url, json=approve(chat, draft)).status_code == 409
    assert not shop.posts and not shop.reads


def test_merchant_lost_authority_and_expiry_never_trigger_a_post(tmp_path, monkeypatch):
    _, c, rt, shop, _, key = harness(tmp_path, monkeypatch)
    path, approval = prepare(c, PROMPT, "claim")
    shop.claimed = True
    assert c.post(path, json=approval).status_code == 409
    shop.claimed = False
    for token in ("zn_live_" + "z" * 44, "zn_test_" + "y" * 44):
        key.write_text(token)
        assert c.post(path, json=approval).status_code == 409
    key.write_text("zn_test_" + "z" * 44)
    rt.store.clock = lambda: NOW + timedelta(minutes=15)
    assert c.post(path, json=approval).status_code == 409
    rt.store.clock = lambda: NOW
    shop.approval = lambda: rt.store.logout(c.cookies["desk_companion_session"])
    assert c.post(path, json=approval).status_code == 403
    assert not shop.posts


def test_receipts_bind_every_line_and_never_count_a_hold_as_a_capture():
    sandbox = Sandbox()
    offer = zinc.test_quote(listing(EBAY), 2, {"size": "128 GB"})
    r = {"selected": offer, "reference": "audit", "approved": 2500}
    mock = sandbox.order(
        dict(
            products=[zinc.specification(offer)],
            metadata={"alice_test": "audit"},
            shipping_address=zinc.EXAMPLE_SHIPPING,
        )
    )
    proof = zinc.receipt(mock, r)
    assert not proof["paid"] and proof["captured_minor"] is None
    for patch in (
        lambda d: d["items"][0].update(url=ALT),
        lambda d: d["items"][0].update(quantity=1),
        lambda d: d["items"][0].update(variant=None),
        lambda d: d["items"].append(d["items"][0]),
        lambda d: d["shipping_address"].update(city="Another"),
        lambda d: d["metadata"].update(alice_test="different"),
        lambda d: d["payment"].update(simulated=False),
        lambda d: d["payment"].update(captured_cents=0),
        lambda d: d["payment"].update(state="captured", captured_cents=2400),
        lambda d: d["payment"].update(authorized_cents=2600),
        lambda d: d["job_result"].update(success=False),
        lambda d: d["job_result"]["price_components"].update(tax=2),
        lambda d: d["job_result"]["price_components"].update(currency="SGD"),
        lambda d: d["tracking_numbers"][0].update(status="shipped"),
        lambda d: d["tracking_numbers"][0].update(order_item_ids=[]),
        lambda d: d.update(merchant_order_ids=["not-the-original"]),
    ):
        data = deepcopy(mock)
        patch(data)
        with pytest.raises((DomainError, ValueError, KeyError)):
            zinc.receipt(data, r)
    mock["payment"].update(state="captured", captured_cents=2609)
    captured = zinc.receipt(mock, r)
    assert captured["paid"] and zinc.compatible(proof, captured)
    assert not zinc.compatible(captured, proof)
