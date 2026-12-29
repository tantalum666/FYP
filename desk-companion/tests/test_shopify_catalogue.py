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
        self.title = "Current paper notebook"
        self.variant_title = "A5 navy"
        self.on_detail = None
        self.fail = False
        self.options = []
        self.product_media = []
        self.variant_media = []
        self.other_variant = None

    def shirts(self):
        self.title = "Classic T-shirt"
        self.variant_title = "Cotton crew tee"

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
            "title": self.variant_title,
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
            "media": self.variant_media,
            "rating": {"value": 4.7, "scale_min": 1, "scale_max": 5, "count": 91},
        }
        product = {
            "id": "gid://shopify/p/321",
            "title": self.title,
            "media": self.product_media,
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


def test_only_shopify_product_pictures_are_admitted_by_the_app_document(tmp_path, monkeypatch):
    import desk.app as module

    web = tmp_path / "frontend" / "dist"
    web.mkdir(parents=True)
    for name in ("index.html", "card.html"):
        (web / name).write_text("<!doctype html>")
    monkeypatch.setattr(module, "__file__", str(tmp_path / "backend/desk/app.py"))
    app = create_app(tmp_path / "private", scheduler=False, connector_configs=())
    with TestClient(app) as browser:
        for path in ("/", "/index.html", "/card.html"):
            response = browser.get(path)
            assert response.status_code == 200
            rules = {k: values for k, *values in (
                part.split() for part in response.headers["content-security-policy"].split(";")
            )}
            assert rules["script-src"] == ["'self'", "'wasm-unsafe-eval'"]
            assert rules["connect-src"] == ["'self'"]
            assert rules["frame-ancestors"] == ["'none'"]
            allowed = ["'self'", "data:", "blob:"]
            if path != "/card.html":
                allowed.append("https://cdn.shopify.com/s/files/")
            assert rules["img-src"] == allowed


def test_prefer_exact_variant_photo_and_skip_untrusted_media(catalog):
    client, _, source, _ = catalog
    root = "https://cdn.shopify.com/s/files/1/2345/6789/files/"
    source.product_media = [{"type": "image", "url": root + "overview.jpg"}]
    source.variant_media = [{"type": "image", "url": url} for url in (
        "https://cdn.shopify.com.other.com/s/files/foreign.png",
        "https://cdn.shopify.com/apps/unrelated.png",
        root + "%2e%2e/%2e%2e/other.png", root + "payload.svg", root + "navy.png?v=101",
    )]
    _, path, params = original(client)
    assert client.get(path, params=params).json()["offers"][0]["image"] == root + "navy.png?v=101"
    source.variant_media.pop()
    assert client.get(path + "/choices/1", params=params).json()["image"] == root + "overview.jpg"
    source.product_media = [{"type": "video", "url": root + "overview.jpg"}]
    assert "image" not in client.get(path + "/choices/1", params=params).json()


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
    result = c.get(path, params=params).json()
    assert result["comparison"]["count"] == 0 and "lowest_price" not in result["comparison"]
    assert result["offers"][0]["amount_minor"] == 3000
    assert "checkout_url" not in result["offers"][0]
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
    request = send(c, "natural-want", "我要两本 A5 笔记本，帮我挑一下").json()
    assert request["kind"] == "real_shop_catalog" and "proposal" not in request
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
    supplier.shirts()
    rt.shop_orders.enabled = True
    rt.shop_orders.shopify_only = False  # Exercise both catalogs being explicitly available.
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
    # Refresh the original card so its live checkout cannot stay on-screen
    # when the user switches to a test and the dev store is unavailable.
    assert pay["kind"] == "real_shop_catalog" and "shopping_order" not in pay
    assert pay["catalog_handle"]["token"] == handle["token"]
    assert pay["catalog_handle"]["query"]["test_checkout"] is True
    assert "开发店还没接通" in pay["message"]
    with rt.store.connection() as db:
        assert not db.execute("SELECT count(*) FROM sandbox_shop_orders").fetchone()[0]


def test_explicit_test_store_can_continue_in_same_conversation(catalog):
    client, rt, supplier, model = catalog
    rt.shop_orders.enabled = True
    rt.shop_orders.shopify_only = False  # Explicitly emulate the earlier test merchant.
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


def test_late_read_of_previous_selection_cannot_replace_newer_review(catalog):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    client, _, supplier, _ = catalog
    supplier.other_variant = {
        "id": "gid://shopify/ProductVariant/52",
        "seller": {"id": "gid://shopify/Shop/789", "name": "Second seller",
                   "domain": "other.myshopify.com", "url": "https://stationery.example.hk"},
    }
    _, path, scope = original(client)
    entered, release = Event(), Event()

    def delay():
        supplier.on_detail = None
        entered.set()
        assert release.wait(6)

    supplier.on_detail = delay
    with ThreadPoolExecutor(max_workers=1) as pool:
        older = pool.submit(client.get, path + "/choices/1", params=scope)
        try:
            assert entered.wait(5)
            current = client.get(path + "/choices/2", params=scope).raise_for_status().json()
        finally:
            release.set()
        assert older.result().status_code == 409
    latest = client.get(path, params=scope).json()["checked_offer"]
    assert current["number"] == latest["number"] == 2
    assert latest["seller"] == current["seller"]


def test_select_and_compare_the_last_catalogue_without_a_second_search(catalog):
    client, rt, supplier, model = catalog
    supplier.other_variant = {
        "id": "gid://shopify/ProductVariant/52",
        "seller": {"id": "gid://shopify/Shop/789", "name": "Second seller",
                   "domain": "other.myshopify.com", "url": "https://stationery.example.hk"},
        "price": {"amount": 4800, "currency": "HKD"},
        "rating": {"value": 5.0, "count": 1, "scale_max": 5},
    }
    initial, path, scope = original(client, {"query": "notebook", "quantity": 2})
    view = client.get(path, params=scope).json()
    assert len(view["offers"]) == 2
    comparison = view["comparison"]
    assert comparison["lowest_price"] == comparison["most_reviewed"] == [2]
    assert comparison["highest_rating"] == [1]
    compared = send(client, "compare", "哪款性价比最高？", **scope).json()
    assert "第 2 款" in compared["message"] and "运费" in compared["message"]
    chosen = send(client, "second", "嗯选第二件吧", **scope).json()
    assert chosen["catalog_handle"] == initial["catalog_handle"]
    detail = client.get(path, params=scope).json()["checked_offer"]
    assert detail["number"] == 2 and "checkout_url" not in detail
    assert [name for name, _ in supplier.calls] == ["search_catalog", "get_product"]
    assert not model.requests
    assert send(client, "second", "嗯选第二件吧", **scope).json()["catalog_handle"] == initial["catalog_handle"]
    assert len(supplier.calls) == 2
    model.next_calls = [("review_current_offer", {"category": "product", "action": "most_reviewed"})]
    phrase = send(client, "express", "评价基数大一点的那个，给我核对下", **scope).json()
    assert phrase["catalog_handle"] == initial["catalog_handle"]
    assert len(supplier.calls) == 3 and supplier.calls[-1][0] == "get_product"
    with rt.store.connection() as db:
        saved = " ".join(r[0] for r in db.execute("SELECT result FROM assistant_replies"))
        assert "Fixture Stationery" not in saved and "gid://shopify" not in saved
        assert not db.execute("SELECT count(*) FROM sandbox_shop_orders").fetchone()[0]


def test_quantity_and_a_new_topic_do_not_pick_from_an_old_list(catalog):
    client, _, supplier, model = catalog
    _, _, scope = original(client)
    model.next_calls = [("public_shop_search", {"query": "notebook", "quantity": 2})]
    changed = send(client, "quantity", "2件", **scope).json()
    assert changed["catalog_handle"]["query"]["quantity"] == 2
    model.next_calls = []
    model.final = "你想订哪家酒店？"
    send(client, "hotel", "我想换个话题，看看酒店", **scope).raise_for_status()
    response = send(client, "other-choice", "选第一个", **scope).json()
    assert "catalog_handle" not in response
    assert [name for name, _ in supplier.calls] == ["search_catalog", "search_catalog"]


def paginated(rt, supplier, *, before_append=None):
    first_cursor = "shopify-private-cursor"

    def gateway(request):
        data = supplier.handle(request).json()
        listing = data["result"]["structuredContent"]
        name, payload = supplier.calls[-1]
        if name == "get_product":
            return httpx.Response(200, json=data)
        page = payload["pagination"]
        assert page["limit"] > 10
        first = "cursor" not in page
        if not first:
            assert page["cursor"] == first_cursor
            if before_append:
                before_append()
        template = listing["products"][0]
        products = []
        for n in (range(12) if first else range(11, 17)):
            product = deepcopy(template)
            product["id"] += str(n)
            product["title"] = f"Notebook {n}"
            product["variants"][0]["id"] += str(n)
            product["variants"][0]["price"]["amount"] = 2900 - 10 * n
            if n == 14:
                product["variants"][0]["availability"]["available"] = False
            products.append(product)
        listing.update(products=products, pagination={
            "has_next_page": first, "cursor": first_cursor if first else None, "total_count": 1250,
        })
        return httpx.Response(200, json=data)

    rt.shop_catalogue.api.transport = httpx.MockTransport(gateway)


def test_catalogue_pagination_keeps_numbers_terms_and_cursors_private(catalog):
    c, rt, supplier, model = catalog
    paginated(rt, supplier)
    _, path, scope = original(c, {"query": "notebook", "quantity": 2, "max_total_minor": 6000})
    first = c.get(path, params=scope).json()
    assert len(first["offers"]) == 12 and first["has_more"] and first["page"] == 1
    assert "shopify-private-cursor" not in json.dumps(first)
    request = {"params": {**scope, "after_page": 1}, "headers": {"X-Desk-Request": "1"}}
    second = c.post(path + "/more", **request)
    assert second.status_code == 200 and "shopify-private-cursor" not in second.text
    view = second.json()
    assert view["offers"][:12] == first["offers"]
    assert len(view["offers"]) == 16 and view["page"] == 2 and not view["has_more"]
    assert view["offers"][-1]["number"] == 16 and view["comparison"]["lowest_price"] == [16]
    assert view["scanned"] == 18 and first["expires"] == view["expires"]
    assert c.post(path + "/more", **request).json() == view
    assert len(supplier.calls) == 2 and not model.requests
    assert all(p["filters"]["price"] == {"max": 3000} for _, p in supplier.calls)


def test_next_page_by_chat_and_large_ordinals_do_not_change_quantity(catalog):
    from desk.offer_review import direct_choice

    c, rt, supplier, model = catalog
    paginated(rt, supplier)
    _, path, scope = original(c)
    response = send(c, "next-items", "再找几款", **scope).json()
    assert response["catalog_handle"]["start_at"] == 13
    assert c.get(path, params=scope).json()["page"] == 2
    chat = rt.voice.conversations.entries[scope["conversation_id"]]
    for text in ("第十一款", "选第11个", "帮我看看第十一件"):
        assert direct_choice(chat, text).number == 11
    assert not direct_choice(chat, "十一件")
    assert not direct_choice(chat, "我不想要第十一件")
    assert not model.creations


def test_quantity_reply_preserves_both_budgets_and_does_not_call_model(catalog):
    c, _, supplier, model = catalog
    supplier.shirts()
    query = {"query": "plain white T-shirt", "size": "XL", "color": "White",
             "max_unit_minor": 3400, "max_total_minor": 6000}
    _, _, scope = original(c, query)
    response = send(c, "qty-cn", "两件。", **scope).json()
    assert response["catalog_handle"]["query"] == {**query, "quantity": 2, "country": "HK", "currency": "HKD"}
    assert supplier.calls[-1][1]["filters"]["price"] == {"max": 3000} and not model.requests


def test_catalogue_arrives_before_remote_cleanup_and_does_not_replay(catalog):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    client, rt, supplier, model = catalog
    blocked, release = Event(), Event()
    deletes = []
    def provider(request):
        if request.method == "DELETE":
            deletes.append(request.url.path)
            blocked.set()
            assert release.wait(8)
        return model(request)
    rt.text_ai.transport = httpx.MockTransport(provider)
    rt.text_ai.sessions.start_cleanup()
    model.next_calls = [("public_shop_search", {"query": "notebook"})]
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            lookup = pool.submit(send, client, "handoff", "请找一款笔记本")
            assert blocked.wait(5)
            response = lookup.result(timeout=2).json()
            assert response["catalog_handle"] and len(supplier.calls) == 1
            assert send(client, "handoff", "请找一款笔记本").json()["catalog_handle"] == response["catalog_handle"]
            rt.text_ai.sessions.reap()
            assert len(deletes) == len(model.creations) == 1
        finally:
            release.set()
            rt.text_ai.sessions.shutdown()
    assert not model.sessions
    with rt.store.connection() as db:
        assert db.execute("SELECT count(*) FROM text_provider_sessions").fetchone()[0] == 0


def test_delayed_catalogue_page_cannot_restore_forgotten_offers(catalog):
    c, rt, supplier, _ = catalog
    def forget():
        rt.shop_catalogue.forget({"kind": "owner", "session": c.cookies[COOKIE]}, scope["conversation_id"])
    paginated(rt, supplier, before_append=forget)
    _, path, scope = original(c)
    assert c.post(path + "/more", params={**scope, "after_page": 1},
                  headers={"X-Desk-Request": "1"}).status_code == 410
    assert c.get(path, params=scope).status_code == 410


def test_saved_product_dialogue_contains_no_checkout_handle_or_shared_model_context(catalog):
    from test_home_continuity import preferences

    client, rt, supplier, model = catalog
    client.headers["X-Desk-Request"] = "1"
    preferences(client).raise_for_status()
    first, _, scope = original(client)
    text = "就选第一款"
    chosen = send(client, "select", text, **scope).json()
    assert chosen["catalog_handle"] == first["catalog_handle"]
    history = client.get("/api/assistant/continuity").json()["turns"]
    assert history[-2]["body"] == text and history[-1]["id"] == chosen["history_ids"][1]
    assert not any(secret in json.dumps(history) for secret in (
        first["catalog_handle"]["token"], supplier.domain, supplier.seller, "checkout_url",
    ))
    assert not rt.home_history.provider_turns({"kind": "owner", "session": client.cookies[COOKIE]}, "text")


def test_comparing_mixed_currencies_and_tied_ratings_never_picks_a_seller(catalog):
    client, _, supplier, _ = catalog
    supplier.other_variant = {
        "id": "gid://shopify/ProductVariant/52",
        "seller": {"id": "gid://shopify/Shop/789", "name": "Another shop",
                   "domain": "other.myshopify.com", "url": "https://stationery.example.hk"},
        "price": {"amount": 100, "currency": "USD"},
    }
    _, path, scope = original(client)
    view = client.get(path, params=scope).json()
    assert [offer["currency"] for offer in view["offers"]] == ["HKD", "USD"]
    assert view["comparison"]["priced"] == 1 and len(view["comparison"]["highest_rating"]) == 2
    send(client, "cheapest", "选最便宜的", **scope).raise_for_status()
    assert len(supplier.calls) == 1
    assert "checked_offer" not in client.get(path, params=scope).json()


def test_apparel_quantity_is_not_a_multipack_size():
    from desk.shopify_catalog_provider import CatalogQuery, matches_options

    pack = {"title": "Icy 3-Pack Heavyweight Blank T-Shirt (White)"}
    single = CatalogQuery(query="white T-shirt", quantity=2)
    assert not matches_options({"title": "White XL"}, single, pack)
    assert matches_options({"title": "White XL"}, CatalogQuery(query="pack of 3 tees"), pack)
    assert not matches_options({"title": "2件装"}, single)
    assert matches_options({"title": "White 2XL"}, single)


def test_value_pick_compares_only_available_rated_items_in_the_quoted_currency():
    from desk.shopify_catalogue import compare_offers, comparison_message

    def item(n, price, rating, count, currency="HKD", **extra):
        return dict(number=n, amount_minor=price, currency=currency, available=True,
                    rating={"value": rating, "count": count}, **extra)

    rows = [item(1, 7000, 5, 1), item(2, 7499, 4.8, 121), item(3, 9900, 4.6, 195),
            item(4, 5, 5, 620, "USD"), item(5, 400, 5, 1000, within_budget=False)]
    result = compare_offers(rows, "HKD", 2)
    assert result["value_pick"] == dict(number=2, quantity=2, compared=3, currency="HKD",
                                        subtotal_minor=14998, value=4.8, count=121)
    words = comparison_message(dict(comparison=result, offers=rows, query={"currency":"HKD"}), True)
    assert "第 2 款" in words and "149.98" in words and "121" in words and "运费" in words
    rows[2]["rating"] = None
    assert "value_pick" not in compare_offers(rows, "HKD")


def test_compare_subtotals_and_review_counts_only_for_in_stock_matching_currency():
    from desk.shopify_catalogue import compare_offers

    def offer(number, amount, count, currency="HKD", **updates):
        return {"number": number, "amount_minor": amount, "currency": currency, "available": True,
                "rating": {"value": 4.5, "count": count}, **updates}

    rows = [
        offer(1, 7300, 1), offer(2, 52000, 22), offer(3, 30000, 623),
        offer(4, 1295, 1500, "AUD"), offer(5, 6000, 3000, available=False),
    ]
    result = compare_offers(rows, "HKD", 2)
    assert result["tradeoff"] == {"cheapest": 1, "alternative": 3, "currency": "HKD",
                                    "difference_minor": 45400, "quantity": 2,
                                    "cheapest_count": 1, "alternative_count": 623}
    assert result["priced"] == 3 and result["lowest_price"] == [1]
    assert result["most_reviewed"] == [4]
    for ambiguous in (offer(6, 7300, 3), offer(6, 12000, 623)):
        assert "tradeoff" not in compare_offers(rows + [ambiguous], "HKD", 2)
    rows[0].pop("rating")
    assert "tradeoff" not in compare_offers(rows, "HKD", 2)


def test_compared_offers_are_visible_before_expanding_and_keep_supplier_order_within_groups():
    from desk.shopify_catalogue import CatalogQuery, first_page

    rows = [{"offer": {
        "seller": str(i), "amount_minor": cost, "available": True, "currency": currency,
        "rating": {"count": count, "value": 4.5},
    }} for i, (cost, count, currency) in enumerate([
        (7300, 1, "HKD"), (52000, 22, "HKD"), (30000, 623, "HKD"),
        (3900, 1, "HKD"), (1295, 3, "AUD"), (2400, 1, "USD"),
    ], 1)]
    preview = first_page(rows, CatalogQuery(query="White T-shirt", quantity=2))
    assert [offer["offer"]["seller"] for offer in preview] == ["1", "3", "4", "2", "5", "6"]
    assert rows[1]["offer"]["seller"] == "2"


@pytest.mark.parametrize("color", ["纯白", "白色", "純白色", "pure white", "White"])
def test_catalogue_filters_and_variant_readback_use_the_same_option_names(catalog, color):
    client, _, source, _ = catalog
    source.shirts()
    source.options = [{"name": "Colour", "label": "White"}, {"name": "Size", "label": "X-LARGE"}]
    _, path, scope = original(client, {"query": "tshirt", "size": "xl", "color": color, "quantity": 2})
    assert source.calls[0][1]["filters"]["attributes"] == [
        {"name": "Color", "values": ["White"]}, {"name": "Size", "values": ["XL"]},
    ]
    assert client.get(path + "/choices/1", params=scope).is_success
    for replacement in (("Off White", "XL"), ("White", "XXL")):
        source.options = [{"name": "颜色", "label": replacement[0]}, {"name": "尺碼", "label": replacement[1]}]
        assert client.get(path + "/choices/1", params=scope).status_code == 409
        assert "checked_offer" not in client.get(path, params=scope).json()


@pytest.mark.parametrize("product", [{"query": "USB flash drive 128GB"}, {"query": "U盘", "size": "128 GB"}])
def test_storage_size_must_match_the_actual_variant_even_in_a_multi_capacity_listing(catalog, product):
    client, _, source, _ = catalog
    source.title, source.variant_title = "USB flash drive 32GB 64GB 128GB", "128 GB"
    source.options = [{"name": "Internal storage capacity", "label": "128 GB"}]
    source.other_variant = {
        "id": "gid://shopify/ProductVariant/66", "title": "USB Drive 32GB 64GB 128GB 256GB",
        "options": [{"name": "Internal storage capacity", "label": "32 GB"}],
    }
    _, path, scope = original(client, product)
    assert "128GB" in source.calls[0][1]["query"]
    assert "attributes" not in source.calls[0][1]["filters"]
    offers = client.get(path, params=scope).json()["offers"]
    assert len(offers) == 1 and offers[0]["options"]["capacity"] == "128 GB"
    source.options = [{"name": "Internal storage capacity", "label": "64 GB"}]
    assert client.get(path + "/choices/1", params=scope).status_code == 409
    assert client.get(path, params=scope).json()["comparison"]["count"] == 0
