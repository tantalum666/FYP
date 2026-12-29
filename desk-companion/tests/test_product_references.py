"""Continue a recommendation by reference, without delegating seller identity or approval."""

from copy import deepcopy

import httpx
import pytest

from desk.offer_review import OfferChoice
from desk.shopify_development import DevStore
from test_shopify_catalogue import catalog, original, send  # noqa: F401
from test_shopify_development import ACCOUNT, HEADERS, Shopify, dev  # noqa: F401


@pytest.fixture
def choices(catalog):  # noqa: F811
    client, runtime, feed, model = catalog
    store = Shopify()
    runtime.shop_orders.shopify_only = True
    runtime.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(store.handle))

    def competitors(request):
        doc = feed.handle(request).json()
        body = doc["result"]["structuredContent"]
        product = body.get("product") or body["products"][0]
        source, = product["variants"]
        for index, amount, stars, count in [(71, 2099, 5, 1), (72, 3399, 4.1, 222)]:
            offer = deepcopy(source)
            offer.update(id=f"gid://shopify/ProductVariant/{index}")
            offer["seller"].update(id=f"gid://shopify/Shop/{index}", name=f"Shop {index}")
            offer["price"]["amount"] = amount
            offer["rating"].update(value=stars, count=count)
            product["variants"].insert(0 if index == 71 else 2, offer)
        return httpx.Response(200, json=doc)

    runtime.shop_catalogue.api.transport = httpx.MockTransport(competitors)
    reply, path, scope = original(client, {"query": "notebook", "quantity": 1, "max_total_minor": 5500})
    return client, feed, store, model, reply["catalog_handle"], path, scope


@pytest.mark.parametrize("via_model", [False, True])
def test_accepts_last_value_pick_and_rechecks_whole_budget(choices, via_model):
    client, feed, store, model, handle, path, scope = choices
    summary = send(client, "compare", "哪款性价比最高？", **scope).json()
    assert "第 2 款" in summary["message"]
    words = "那就你推荐的那款，两件，用测试卡"
    if via_model:
        words = "Make it two of your pick. Let's use test checkout."
        model.next_calls = [("review_current_offer", {
            "action": "test_checkout", "category": "product",
            "product_reference": "recommendation", "quantity": 2,
        })]
    picked = send(client, "take", words, **scope).json()["catalog_handle"]
    assert bool(model.creations) == via_model
    assert picked["expires"] == handle["expires"] and picked.get("show_test")
    assert client.get(path, params=scope).status_code == 410
    path = path.rsplit("/", 1)[0] + "/" + picked["token"]
    view = client.get(path, params=scope).json()
    assert view["query"]["quantity"] == 2 and view["checked_offer"]["number"] == 2
    assert [offer["within_budget"] for offer in view["offers"]] == [True, True, False]
    assert view["comparison"]["count"] == 2
    assert not view["checked_offer"]["guest_checkout_available"]
    assert [name for name, _ in feed.calls] == ["search_catalog", "get_product"]
    changed = send(client, "change", "改成三本", **scope).json()
    assert "超出预算" in changed["message"]
    assert not changed["catalog_handle"].get("show_test")
    assert not store.writes


def test_unavailable_suggestion_cannot_silently_switch_to_another_shop(choices):
    client, feed, store, _, _, path, scope = choices
    feed.stock = False
    client.get(path + "/choices/2", params=scope).raise_for_status()
    answer = send(client, "take", "你推荐的那款，用测试卡", **scope).json()
    assert "序号" in answer["message"] and not answer["catalog_handle"].get("show_test")
    assert [name for name, _ in feed.calls] == ["search_catalog", "get_product"]
    assert not store.writes


def test_lost_draft_is_readable_and_blocks_rebinding_same_selection(dev):  # noqa: F811
    client, _, _, store, path, scope, body = dev
    store.lost = True
    assert client.post(path, headers=HEADERS, params=scope, json=body).status_code == 502
    follow = send(client, "revise", "改成三件", **scope).json()
    assert "草稿" in follow["message"] and follow["catalog_handle"]["query"]["quantity"] == 2
    assert client.get(path, params=scope).json()["state"] == "awaiting_test_payment"
    assert len(store.writes) == 1


@pytest.mark.parametrize("updates", [{"category": "hotel"}, {"number": 1}, {"action": "price_alert"}])
def test_product_reference_does_not_extend_to_other_lists(updates):
    with pytest.raises(ValueError):
        OfferChoice.model_validate({
            "category": "product", "action": "inspect", "product_reference": "selection", **updates,
        })
