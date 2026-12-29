"""Explicit item searches and short, anonymous buying requests use the same variant rules."""

import json

import httpx
import pytest

from desk.shopify_catalog_provider import CatalogQuery, matches_options
from test_shopify_catalogue import catalog, send  # noqa: F401


@pytest.mark.parametrize("ask", [
    "查真实商品 纯白 XL T 恤，两件",
    "在 Shopify 找两件白色的 XL 短袖T恤",
    "Search Shopify for two white XL T-shirts",
    "查真實商品 XL，純白，T裇，2件",
])
def test_direct_order_in_any_word_order_stays_a_read(catalog, ask):  # noqa: F811
    client, runtime, feed, model = catalog
    feed.shirts()
    feed.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "X-Large"}]
    result = send(client, "find-white", ask).raise_for_status().json()
    query = result["catalog_handle"]["query"]
    assert (query["color"], query["size"], query["quantity"]) == ("White", "XL", 2)
    assert len(feed.calls) == 1 and feed.calls[0][0] == "search_catalog"
    actual = feed.calls[0][1]
    assert actual["filters"]["attributes"] == [
        {"name": "Color", "values": ["White"]}, {"name": "Size", "values": ["XL"]},
    ]
    assert actual["query"] == "t-shirt" and not model.requests
    assert not result["saved"] and not runtime.assistant.proposals()


def test_buy_then_quantity_without_a_model_preserves_explicit_attributes(catalog):  # noqa: F811
    client, runtime, feed, model = catalog
    runtime.shop_orders.shopify_only = True
    runtime.text_ai.config.provider = "none"
    feed.shirts()
    feed.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "XL"}]
    first = send(client, "variant", "买tshirt，纯白，xl").json()
    second = send(client, "count", "2件", conversation_id=first["conversation_id"]).json()
    query = second["catalog_handle"]["query"]
    assert (query["color"], query["size"], query["quantity"]) == ("White", "XL", 2)
    previous = first["catalog_handle"]["token"]
    assert second["catalog_handle"]["replaces"] == previous
    old = client.get("/api/assistant/shopify-catalog/" + previous + "/choices/1",
                     params={"conversation_id": first["conversation_id"]})
    assert old.status_code in (404, 410)
    assert not model.requests
    assert all(method == "search_catalog" for method, _ in feed.calls)


@pytest.mark.parametrize("text", ["2piece pack tee", "2PACK-TEE", "白色3件裝", "Pack of 2 T-shirts"])
def test_pack_cannot_be_an_individual_shirt_with_or_without_spaces(text):
    assert not matches_options({"title": text}, CatalogQuery(query="纯白 T 恤", quantity=2))


@pytest.mark.parametrize("query,wrong,right,option", [
    ("T-shirt", "Current paper notebook", "White crew neck tee", ("Size", "XL")),
    ("T 恤", "Cotton shorts", "純棉短袖T恤", ("Size", "XL")),
    ("U盘 128GB", "128 GB memory card", "Ultra USB 3.0 flash drive", ("Capacity", "128GB")),
    ("USB flash drive 128GB", "128GB smartphone", "Clé USB 128 GB", ("Capacity", "128GB")),
])
def test_a_matching_option_on_the_wrong_product_never_enters_the_comparison(
    catalog, query, wrong, right, option,  # noqa: F811
):
    client, _, feed, _ = catalog
    feed.title = wrong
    feed.variant_title = right  # The item heading and variant can disagree.
    feed.options = [{"name": option[0], "label": option[1]}]
    search = {"query": query, "test_checkout": True}
    if option[0] == "Size":
        search["size"] = "XL"

    def lookup(key):
        response = send(client, key, "查一下这款", public_shop_query=search).raise_for_status().json()
        path = "/api/assistant/shopify-catalog/" + response["catalog_handle"]["token"]
        return path, {"conversation_id": response["conversation_id"]}

    url, params = lookup("mismatch")
    assert client.get(url, params=params).json()["offers"] == []
    feed.title = right
    url, params = lookup("match")
    def get():
        return client.get(url + "/choices/1", params=params)

    assert get().raise_for_status().json()["title"] == right
    # Same merchant, variant ID and amount, but the product no longer matches.
    feed.title = wrong
    assert get().status_code == 409
    after = client.get(url, params=params).json()
    assert "checked_offer" not in after and after["comparison"]["count"] == 0
    assert all(op in {"search_catalog", "get_product"} for op, _ in feed.calls)


def test_conflicting_options_and_pack_sizes_are_not_comparable():
    size = {"name": "Size", "label": "XL"}
    query = CatalogQuery(query="T-shirt", size="XL")
    assert not matches_options({"options": [{"name": "尺码", "label": "L"}, size]}, query, {"title": "Tee"})
    assert matches_options({"options": [{"name": "尺码", "label": "X-Large"}, size]}, query, {"title": "Tee"})
    assert not matches_options({"title": "1-pack", "options": [size]}, query, {"title": "T-shirts 3-pack"})


@pytest.mark.parametrize("fail", [False, True])
def test_value_comparison_broadens_small_first_page_at_most_once(catalog, fail):  # noqa: F811
    client, runtime, feed, _ = catalog

    def pages(request):
        result = feed.handle(request).json()
        listing = result["result"]["structuredContent"]
        product = listing["products"][0]
        page = json.loads(request.content)["params"]["arguments"]["catalog"]["pagination"]
        if "cursor" in page:
            assert page["cursor"] == "short-list-page-two"
            if fail:
                return httpx.Response(429, json={"error": "rate limit"})
            product["variants"][0]["id"] += "2"
            product["variants"][0]["seller"]["id"] += "2"
            listing["pagination"] = {"has_next_page": True, "cursor": "third"}
        else:
            listing["pagination"] = {"has_next_page": True, "cursor": "short-list-page-two"}
        return httpx.Response(200, json=result)

    runtime.shop_catalogue.api.transport = httpx.MockTransport(pages)
    first = send(client, "read", "查真实商品 A5 笔记本").json()
    path = "/api/assistant/shopify-catalog/" + first["catalog_handle"]["token"]
    query = {"conversation_id": first["conversation_id"]}
    before = client.get(path, params=query).json()
    assert len(before["offers"]) == 1
    result = send(client, "advice", "哪款性价比最高？", **query).json()
    assert len(feed.calls) == 2
    assert "short-list-page" not in json.dumps(result)
    after = client.get(path, params=query).json()
    assert before["offers"][0] == after["offers"][0]
    assert len(after["offers"]) == (1 if fail else 2)
    assert before["expires"] == after["expires"]
    assert ("下一批" in result["message"]) == fail
    assert not after.get("checked_offer")


def test_shopping_test_request_holds_until_specs_are_clear(catalog):  # noqa: F811
    client, runtime, feed, model = catalog
    runtime.text_ai.config.provider = "none"
    assert runtime.shop_orders.shopify_only and not runtime.shop_catalogue.dev_orders.enabled
    feed.shirts()
    feed.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "XL"}]
    ask = send(client, "begin", "我想测试买东西").json()
    assert "测试" in ask["message"] and "暂时不能测试付款" in ask["message"] and not feed.calls
    chat = ask["conversation_id"]
    item = send(client, "specs", "买tshirt，纯白，xl", conversation_id=chat).json()
    assert item["catalog_handle"]["query"]["test_checkout"] is True
    count = send(client, "quantity", "2件", conversation_id=chat).json()
    handle = count["catalog_handle"]
    assert handle["query"]["quantity"] == 2 and handle["query"]["test_checkout"] is True
    review = client.get("/api/assistant/shopify-catalog/" + handle["token"] + "/choices/1",
                        params={"conversation_id": chat}).json()
    assert not review["guest_checkout_available"] and not model.requests
    assert review["test_checkout_available"] is False and "暂时不能测试付款" in count["message"]
    assert "checkout_url" not in review


def test_separate_exact_details_and_corrections_are_scoped_to_one_item(catalog):  # noqa: F811
    client, runtime, feed, model = catalog
    runtime.text_ai.config.provider = "none"
    runtime.shop_orders.shopify_only = True
    feed.shirts()
    feed.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "L"}]
    chat = send(client, "start-test", "现在我想测试买东西").json()["conversation_id"]
    previous = None
    for i, (words, options) in enumerate([
        ("T 恤", (None, None, None)),
        ("要纯白的", ("White", None, None)),
        ("XL 码", ("White", "XL", None)),
        ("2件", ("White", "XL", 2)),
        ("尺码改成 L", ("White", "L", 2)),
    ]):
        reply = send(client, f"options-{i}", words, conversation_id=chat).json()
        handle = reply["catalog_handle"]
        assert handle["query"]["test_checkout"] is True
        assert tuple(handle["query"].get(k) for k in ("color", "size", "quantity")) == options
        if previous:
            assert handle.get("replaces") == previous
        previous = handle["token"]
    assert not model.requests
    assert len(feed.calls) == 5 and all(method == "search_catalog" for method, _ in feed.calls)
    send(client, "change", "今天几点开会", conversation_id=chat)
    send(client, "unrelated", "换成 XL 吧", conversation_id=chat)
    assert len(feed.calls) == 5


@pytest.mark.parametrize("unclear", [
    "不要买两件白色 XL T 恤", "买白色 XL 或 L 的 T 恤", "买T恤再给老师发消息",
    "买T恤寄到地址一号", "帮我买两件白色T恤再取消机票", "买XLT恤，最多150元",
])
def test_partial_offline_phrase_cannot_silently_drop_conditions(unclear):
    from desk.catalog_keywords import offline_lookup

    assert offline_lookup(unclear) is None
