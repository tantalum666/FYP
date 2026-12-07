"""The real catalogue is a scoped read. Prices, seller links and authority remain separate."""

from copy import deepcopy
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import COOKIE, create_app
from desk.shopify_catalog_provider import PROFILE
from session_protocol_fixture import install_session_protocol


class Catalog:
    def __init__(self):
        self.calls = []
        self.stock = True
        self.amount = 2499
        self.currency = "HKD"
        self.seller = "gid://shopify/Shop/412"
        self.domain = "fixture-stationery.myshopify.com"
        self.variant_id = "gid://shopify/ProductVariant/37"
        self.on_detail = None
        self.fail = False
        self.options = []
        self.other_variant = None

    def handle(self, request):
        body = json.loads(request.content)
        name = body["params"]["name"]
        assert (
            str(request.url) == "https://catalog.shopify.com/api/ucp/mcp"
            and request.method == "POST"
        )
        assert "authorization" not in request.headers and "cookie" not in request.headers
        args = body["params"]["arguments"]
        assert args["meta"] == {"ucp-agent": {"profile": PROFILE}}
        assert name in {"search_catalog", "get_product"} and body["method"] == "tools/call"
        self.calls.append((name, deepcopy(args["catalog"])))
        if self.fail:
            return httpx.Response(429, json={"error": "rate limit"})
        variant = {
            "id": self.variant_id,
            "title": "A5 navy",
            "url": "https://stationery.example.hk/products/paper?shcgid=kept&shclid=also-kept",
            "checkout_url": "https://stationery.example.hk/buy/37:1?attribution/click_id_value=keep",
            "seller": {
                "id": self.seller,
                "name": "Fixture Stationery",
                "domain": self.domain,
                "url": "https://stationery.example.hk",
            },
            "price": {"amount": self.amount, "currency": self.currency},
            "availability": {"available": self.stock},
            "options": self.options,
            "rating": {"value": 4.7, "scale_min": 1, "scale_max": 5, "count": 91},
        }
        product = {
            "id": "gid://shopify/p/321",
            "title": "Current paper notebook",
            "variants": ([{**variant, **self.other_variant}] if self.other_variant else []) + [variant],
        }
        b = {"ucp": {"status": "success", "version": "2026-08-25"}}
        if name == "get_product":
            if self.on_detail:
                self.on_detail()
            b["product"] = product
        else:
            b["products"] = [product]
        return httpx.Response(
            200, json={"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": b}}
        )


@pytest.fixture
def catalog(tmp_path):
    app = create_app(tmp_path, password="fixture", scheduler=False, connector_configs=())
    c = TestClient(app)
    rt = app.state.runtime
    fake = Catalog()
    rt.shop_catalogue.api.transport = httpx.MockTransport(fake.handle)
    c.cookies.set(COOKIE, rt.store.create_owner_session())
    model = install_session_protocol(rt)
    yield c, rt, fake, model
    rt.shop_catalogue.close()


def send(c, operation, text, **fields):
    return c.post(
        "/api/assistant/messages",
        headers={"X-Desk-Request": "1", "X-Operation-Id": operation},
        json={"message": text, "language": "zh", **fields},
    )


def original(c, query=None):
    r = send(
        c, "shop-source", "查真实商品 A5 笔记本", **({"public_shop_query": query} if query else {})
    )
    r.raise_for_status()
    j = r.json()
    assert j["kind"] == "real_shop_catalog", j
    h = j["catalog_handle"]
    return (
        j,
        "/api/assistant/shopify-catalog/" + h["token"],
        {"conversation_id": j["conversation_id"]},
    )


def test_original_search_is_keyless_catalogue_only_and_seller_links_stay_intact(catalog):
    c, rt, provider, model = catalog
    j, path, params = original(c)
    assert len(model.requests) == 0
    assert j["catalog_handle"]["query"] == {
        "query": "A5 笔记本",
        "country": "HK",
        "currency": "HKD",
    }
    sr = c.get(path, params=params)
    assert sr.status_code == 200 and sr.headers["cache-control"] == "no-store"
    (item,) = sr.json()["offers"]
    assert item["amount_minor"] == 2499 and item["available"] is True and "checkout_url" not in item
    assert item["product_url"].endswith("?shcgid=kept&shclid=also-kept")
    selected = c.get(path + "/choices/1", params=params).json()
    assert (
        selected["checkout_url"].endswith("attribution/click_id_value=keep")
        and not selected["price_changed"]
    )
    assert [n for n, _ in provider.calls] == ["search_catalog", "get_product"]
    assert provider.calls[0][1]["filters"] == {"available": True, "ships_to": {"country": "HK"}}
    assert provider.calls[0][1]["context"] == {
        "address_country": "HK",
        "currency": "HKD",
        "language": "zh",
    }
    assert provider.calls[1][1]["filters"] == {"shops": ["gid://shopify/Shop/412"]}
    with rt.store.connection() as db:
        saved = " ".join(v[0] for v in db.execute("SELECT result FROM assistant_replies"))
        assert not any(
            p in saved
            for p in (
                "Fixture Stationery",
                "2499",
                "click_id_value",
                "gid://shopify/ProductVariant",
                "Current paper notebook",
            )
        )
        assert not db.execute("SELECT count(*) FROM sandbox_shop_orders").fetchone()[0]
    again = send(c, "shop-source", "查真实商品 A5 笔记本").json()
    assert again["conversation_id"] == j["conversation_id"] and len(provider.calls) == 2


def test_changed_variant_budget_and_unavailable_stock_suppress_checkout(catalog):
    c, rt, shop, _ = catalog
    _, path, params = original(c, {"query": "A5 paper", "max_unit_minor": 2500})
    shop.amount = 3000
    detail = c.get(path + "/choices/1", params=params).json()
    assert (
        detail["amount_minor"] == 3000
        and detail["price_changed"]
        and not detail["within_unit_budget"]
        and "checkout_url" not in detail
    )
    shop.amount = 2499
    shop.stock = False
    sold = c.get(path + "/choices/1", params=params).json()
    assert sold["available"] is False and "checkout_url" not in sold
    shop.seller = "gid://shopify/Shop/999"
    assert c.get(path + "/choices/1", params=params).status_code == 409
    assert all(name in {"search_catalog", "get_product"} for name, _ in shop.calls)


def test_expiry_other_login_and_forgetting_during_read(catalog):
    c, rt, provider, _ = catalog
    now = [0.0]
    rt.shop_catalogue.clock = lambda: now[0]
    j, path, params = original(c)
    other = TestClient(c.app)
    other.cookies.set(COOKIE, rt.store.create_owner_session())
    assert other.get(path, params=params).status_code == 410
    assert c.get(path, params={"conversation_id": "another-chat"}).status_code == 410
    now[0] = 600
    assert (
        c.get(path, params=params).status_code == 410
        and c.get(path + "/choices/1", params=params).status_code == 410
    )
    assert len(provider.calls) == 1
    now[0] = 601
    fresh = send(c, "again-new", "查真实商品 文具").json()
    token = fresh["catalog_handle"]["token"]
    chat = fresh["conversation_id"]
    p = {"kind": "owner", "session": c.cookies[COOKIE]}

    def forget():
        rt.voice.conversations.forget(p, chat)
        rt.shop_catalogue.forget(p, chat)

    provider.on_detail = forget
    resp = c.get(
        "/api/assistant/shopify-catalog/" + token + "/choices/1", params={"conversation_id": chat}
    )
    assert resp.status_code in {404, 409, 410} and "Fixture Stationery" not in resp.text


@pytest.mark.parametrize("phrase", [
    "A5 本子，送到九龙示例道 8 号",
    "notebook, deliver to 10 Sample Road",
    "手机壳，电话 12345678",
    "A5 paper +852 1234 5678",
])
def test_direct_public_lookup_keeps_delivery_and_contact_details_at_the_desk(catalog, phrase):
    c, _, provider, model = catalog
    reply = send(c, "private-product-query", "查真实商品 " + phrase)
    assert reply.status_code == 200 and reply.json()["kind"] == "clarify"
    assert not provider.calls and not model.requests


def test_natural_model_request_reaches_live_catalogue_and_never_creates_a_test_order(catalog):
    c, rt, provider, model = catalog
    model.next_calls = [
        ("public_shop_search", {"query": "A5 notebooks", "currency": "HKD", "country": "HK"})
    ]
    result = send(c, "natural-public", "我想买真实在售的 A5 笔记本，请查香港商家的款式。").json()
    assert result["kind"] == "real_shop_catalog", result
    assert provider.calls and model.requests
    with rt.store.connection() as db:
        assert not db.execute("SELECT count(*) FROM sandbox_shop_orders").fetchone()[0]
    provider.fail = True
    failure = send(c, "limited", "查真实商品 A4 纸").json()
    assert (
        failure["kind"] == "clarify"
        and failure["error"] == "SHOPIFY_RATE_LIMIT"
        and "shopping_order" not in failure
    )


def test_ordinary_shopping_keeps_color_size_and_quantity_in_shopify(catalog):
    client, rt, supplier, model = catalog
    rt.shop_orders.enabled = True
    model.next_calls = []
    model.final = "你想买哪种商品？"
    first = send(client, "shopping", "我想测试一下买东西").json()
    chat = first["conversation_id"]
    model.final = "纯白 XL T 恤，要几件？"
    send(client, "variant", "买tshirt，纯白，xl", conversation_id=chat).raise_for_status()
    supplier.other_variant = {"id": "gid://shopify/ProductVariant/100",
                              "options": [{"name": "Size", "label": "XXL"}, {"name":"Color", "label":"White"}]}
    supplier.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "X-LARGE"}]
    model.next_calls = [("public_shop_search", {
        "query": "plain T-shirt", "color": "White", "size": "XL", "quantity": 2,
    })]
    third = send(client, "quantity", "2件", conversation_id=chat).json()
    assert third["kind"] == "real_shop_catalog", third
    names = {tool["name"] for call in model.creations for tool in call["agent"]["tools"]}
    assert "public_shop_search" in names and {"sandbox_shop_quote", "sandbox_shop_search"}.isdisjoint(names)
    handle = third["catalog_handle"]
    assert handle["query"]["quantity"] == 2
    assert supplier.calls[0][1]["filters"]["attributes"] == [
        {"name": "Color", "values": ["White"]}, {"name": "Size", "values": ["XL"]},
    ]
    path = "/api/assistant/shopify-catalog/" + handle["token"]
    params = {"conversation_id": chat}
    offer, = client.get(path, params=params).json()["offers"]
    assert offer["options"] == {"size": "X-LARGE", "color": "White"}
    assert offer["rating"] == {"value": 4.7, "count": 91}
    detail = client.get(path + "/choices/1", params=params).json()
    assert detail["guest_checkout_available"] and "checkout_url" not in detail
    supplier.options[-1]["label"] = "XXL"
    assert client.get(path + "/choices/1", params=params).status_code == 409
    model.next_calls = []
    model.final = "Shopify 模拟付款需要接入开发店。"
    pay = send(client, "switch-payment", "那就模拟付款", conversation_id=chat).json()
    assert pay["kind"] == "reply" and "shopping_order" not in pay
    with rt.store.connection() as db:
        assert not db.execute("SELECT count(*) FROM sandbox_shop_orders").fetchone()[0]


def test_explicit_test_store_can_continue_in_same_conversation(catalog):
    client, rt, supplier, model = catalog
    rt.shop_orders.enabled = True
    model.next_calls = []
    first = send(client, "test-mode", "我想用测试店买点东西").json()
    scope = model.creations[-1]["agent"]["tools"]
    assert "public_shop_search" not in {tool["name"] for tool in scope}
    assert "sandbox_shop_quote" in {tool["name"] for tool in scope}
    follow = send(client, "test-mode-details", "两件纯白 XL T 恤", conversation_id=first["conversation_id"])
    follow.raise_for_status()
    scope = model.creations[-1]["agent"]["tools"]
    assert {"sandbox_shop_quote", "public_shop_search"} <= {tool["name"] for tool in scope}
    assert not supplier.calls
