"""The original seller, a dev-store draft and a paid Shopify test transaction are distinct."""

from copy import deepcopy
import json
import re
from urllib.parse import parse_qs

import httpx
import pytest

from desk.app import COOKIE
from desk.shopify_development import DevStore
from test_shop_guest_checkout import Merchant, open_guest
from test_shopify_catalogue import catalog, original, send  # noqa: F401


ACCOUNT = {"domain": "alice-unit.myshopify.com", "shop_id": "gid://shopify/Shop/408",
           "gateway": "bogus", "client_id": "unit-only", "client_secret": "mock-credential"}
HEADERS = {"X-Desk-Request": "1"}


class Shopify:
    def __init__(self):
        self.development = True
        self.scopes = "read_orders,write_draft_orders"
        self.writes = []
        self.lost = False
        self.draft = None
        self.before_read = None
        self.before_create = None

    def handle(self, request):
        assert request.url.host == ACCOUNT["domain"]
        assert request.method == "POST" and "cookie" not in request.headers
        if request.url.path == "/admin/oauth/access_token":
            assert parse_qs(request.content.decode())["grant_type"] == ["client_credentials"]
            return httpx.Response(200, json={"access_token": "access-private",
                                            "expires_in": 86400, "scope": self.scopes})
        assert request.url.path == "/admin/api/2026-10/graphql.json"
        assert request.headers["X-Shopify-Access-Token"] == "access-private"
        body = json.loads(request.content)
        query, v = body["query"], body["variables"]
        if "query TestStore" in query:
            if self.before_create:
                self.before_create()
            data = {"shop": {"id": ACCOUNT["shop_id"], "myshopifyDomain": ACCOUNT["domain"],
                             "plan": {"partnerDevelopment": self.development}}}
        elif "mutation StartTest" in query:
            assert "draftOrderComplete" not in query
            self.writes.append(v["input"])
            line, = v["input"]["lineItems"]
            assert line["requiresShipping"] is False and line["taxable"] is False
            assert line["originalUnitPriceWithCurrency"] == {"currencyCode": "HKD", "amount": "24.99"}
            assert line["quantity"] == 2
            self.draft = {"id": "gid://shopify/DraftOrder/81", "status": "OPEN",
                          "tags": [line["sku"]], "order": None,
                          "lineItems": {"nodes": [{**line, "custom": True}]},
                          "invoiceUrl": "https://alice-unit.myshopify.com/408/invoices/private",
                          "totalPriceSet": {"presentmentMoney": {"amount": "49.98", "currencyCode": "HKD"}}}
            if self.lost:
                raise httpx.ReadTimeout("Lost after create", request=request)
            data = {"draftOrderCreate": {"userErrors": [], "draftOrder": {"id": self.draft["id"]}}}
        elif "query RecoverTestDraft" in query:
            assert v == {"filter": "tag:" + self.draft["tags"][0]}
            data = {"draftOrders": {"nodes": [self.draft]}}
        else:
            assert "query TestDraft" in query and v == {"id": self.draft["id"]}
            if self.before_read:
                self.before_read()
            data = {"draftOrder": self.draft}
        if "draftOrder" in data or "draftOrders" in data:
            # A dev app restricted to drafts and orders cannot read ProductVariant.
            if re.search(r"\bvariant\s*\{", query):
                return httpx.Response(200, json={
                    "data": data,
                    "errors": [{"message": "Access denied for variant field.",
                                "extensions": {"code": "ACCESS_DENIED"}}],
                })
            assert re.search(r"\bcustom\b", query)
            data = deepcopy(data)
            drafts = [data["draftOrder"]] if "draftOrder" in data else data["draftOrders"]["nodes"]
            for draft in drafts:
                if order := draft.get("order"):
                    # Shopify truncates the array if first is specified.
                    if "transactionsCount" in query:
                        order.setdefault("transactionsCount", {
                            "count": len(order["transactions"]), "precision": "EXACT"
                        })
                    if limit := re.search(r"transactions\(first:\s*(\d+)\)", query):
                        order["transactions"] = order["transactions"][:int(limit.group(1))]
        return httpx.Response(200, json={"data": data})

    def pay(self):
        tx = {"id": "gid://shopify/OrderTransaction/277", "status": "SUCCESS", "kind": "SALE",
              "gateway": "bogus", "test": True, "amountSet": deepcopy(self.draft["totalPriceSet"])}
        order = {"id": "gid://shopify/Order/72", "name": "#1034", "test": True, "cancelledAt": None,
                 "displayFinancialStatus": "PAID", "currentTotalPriceSet": deepcopy(self.draft["totalPriceSet"]),
                 "lineItems": deepcopy(self.draft["lineItems"]), "transactions": [tx]}
        self.draft.update(status="COMPLETED", invoiceUrl=None, order=order)
        return order, tx


@pytest.fixture
def dev(catalog):  # noqa: F811
    client, rt, supplier, _ = catalog
    channel = Shopify()
    rt.shop_orders.shopify_only = True
    rt.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(channel.handle))
    _, root, params = original(client, {"query": "notebook", "test_checkout": True, "quantity": 2})
    path = root + "/choices/1"
    detail = client.get(path, params=params).json()
    assert detail["test_checkout_available"] and not detail["guest_checkout_available"]
    assert "checkout_url" not in detail and not channel.writes
    body = {"unit_minor": 2499, "currency": "HKD", "quantity": 2,
            "checked_at": detail["checked_at"], "confirm_test_draft": True}
    assert client.post(path + "/checkout", json={k: body[k] for k in ("unit_minor", "currency", "quantity")},
                       headers=HEADERS, params=params).status_code == 409
    return client, rt, supplier, channel, path + "/test-checkout", params, body


def test_same_price_variant_change_retires_the_approval_until_reselected(dev):
    c, _, supplier, shop, path, params, body = dev
    supplier.variant_title = "B5 red"
    changed = c.post(path, headers=HEADERS, params=params, json=body)
    assert changed.status_code == 409 and not shop.writes
    root = path.split("/choices/")[0]
    view = c.get(root, params=params).json()
    assert "checked_offer" not in view and view["comparison"]["count"] == 0
    assert c.post(path, headers=HEADERS, params=params, json=body).status_code == 409
    assert not shop.writes
    updated = c.get(root + "/choices/1", params=params).raise_for_status().json()
    assert updated["variant"] == "B5 red" and updated["test_checkout_available"]
    assert not updated["guest_checkout_available"]


@pytest.mark.parametrize("enrolled", [False, True])
def test_switch_to_test_after_real_lookup_removes_checkout_even_after_reload(catalog, enrolled):  # noqa: F811
    client, rt, supplier, _ = catalog
    rt.shop_orders.shopify_only = True
    merchant = Merchant(supplier.variant_id)
    rt.shop_catalogue.guest.transport = httpx.MockTransport(merchant.handle)
    shop = Shopify()
    if enrolled:
        rt.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(shop.handle))
    original_result, root, scope = original(client, {"query": "notebook", "quantity": 1})
    path = root + "/choices/1"
    before = client.get(path, params=scope).json()
    assert before["guest_checkout_available"] and before["checkout_url"]
    assert open_guest(client, path + "/checkout", scope, quantity=1).status_code == 200
    assert len(merchant.calls) == 1
    changed = send(client, "test-after-select", "那就模拟付款", **scope).json()
    assert changed["catalog_handle"]["token"] == original_result["catalog_handle"]["token"]
    assert changed["catalog_handle"]["query"]["test_checkout"] is True
    assert ("开发店还没接通" in changed["message"]) is not enrolled
    view = client.get(root, params=scope).json()
    assert "guest_draft" not in view and view["query"]["test_checkout"] is True
    for detail in [view["checked_offer"], client.get(path, params=scope).json()]:
        assert not detail["guest_checkout_available"] and "checkout_url" not in detail
        assert detail["existing_quantity"] is None
        assert detail["test_checkout_available"] is enrolled
    assert open_guest(client, path + "/checkout", scope, quantity=1).status_code == 409
    assert client.get(path + "/checkout", params={**scope, "quantity": 1}).status_code == 409
    again = send(client, "pick-test", "第一款", **scope).json()
    assert again["catalog_handle"]["query"]["test_checkout"] is True
    assert len(merchant.calls) == 1 and not shop.writes


def test_switch_during_seller_lookup_blocks_late_handoff(catalog):  # noqa: F811
    client, rt, supplier, _ = catalog
    rt.shop_orders.shopify_only = True
    merchant = Merchant(supplier.variant_id)
    rt.shop_catalogue.guest.transport = httpx.MockTransport(merchant.handle)
    _, root, scope = original(client, {"query": "notebook", "quantity": 2})
    path = root + "/choices/1"
    assert client.get(path, params=scope).json()["guest_checkout_available"]
    merchant.on_create = lambda: send(client, "late-switch", "用测试卡", **scope).raise_for_status()
    result = open_guest(client, path + "/checkout", scope)
    assert result.status_code == 409 and "continue_url" not in result.text
    assert "guest_draft" not in client.get(root, params=scope).json()
    assert open_guest(client, path + "/checkout", scope).status_code == 409
    assert len(merchant.calls) == 1


def test_only_this_list_switches_to_test_when_the_buyer_starts_a_dev_draft(catalog):  # noqa: F811
    client, rt, supplier, _ = catalog
    rt.shop_orders.shopify_only = True
    channel = Shopify()
    rt.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(channel.handle))
    merchant = Merchant(supplier.variant_id)
    rt.shop_catalogue.guest.transport = httpx.MockTransport(merchant.handle)
    initial, root, scope = original(client, {"query": "notebook", "quantity": 2})
    path = root + "/choices/1"
    current = client.get(path, params=scope).json()
    assert current["test_checkout_available"] and current["guest_checkout_available"]
    body = {"quantity": 2, "unit_minor": 2499, "currency": "HKD",
            "checked_at": current["checked_at"], "confirm_test_draft": True}
    channel.lost = True
    assert client.post(path + "/test-checkout", headers=HEADERS, params=scope, json=body).status_code == 502
    assert open_guest(client, path + "/checkout", scope).status_code == 409
    pending = client.post(path + "/test-checkout", headers=HEADERS, params=scope, json=body).json()
    assert pending["state"] == "awaiting_test_payment"
    reloaded = client.get(root, params=scope).json()
    assert reloaded["query"]["test_checkout"] is True
    assert reloaded["checked_offer"]["test_order"] == pending["id"]
    assert not reloaded["checked_offer"]["guest_checkout_available"]
    assert not merchant.calls and len(channel.writes) == 1
    new = send(client, "independent", "查真实商品 other", **scope).json()
    assert new["catalog_handle"]["token"] != initial["catalog_handle"]["token"]
    separate = "/api/assistant/shopify-catalog/" + new["catalog_handle"]["token"]
    assert client.get(separate + "/choices/1", params=scope).json()["guest_checkout_available"]


def test_shopify_test_invoice_is_not_an_order_and_refresh_checks_both_receipts(dev):
    c, rt, _, shop, path, params, body = dev
    response = send(c, "test-me", "那就模拟付款", **params).json()
    assert response["catalog_handle"]["show_test"] and not shop.writes
    pending = c.post(path, headers=HEADERS, params=params, json=body).json()
    assert pending["state"] == "awaiting_test_payment" and pending["total_minor"] == 4998
    assert "order" not in pending and pending["checkout_url"].endswith("/invoices/private")
    assert c.post(path, headers=HEADERS, params=params, json=body).json() == pending
    assert len(shop.writes) == 1
    assert all(n not in str(shop.writes).lower() for n in ("email", "stationery", "notebook", "address"))
    assert c.get("/api/assistant/purchases?kind=shop").json()["purchases"][0]["status"] == "shopify_test_pending"
    shop.pay()
    paid = c.get(path, params=params).json()
    assert paid["state"] == "completed" and paid["order"] == "#1034" and "checkout_url" not in paid
    receipt = "/api/assistant/purchases/shopify/" + paid["id"]
    verified = c.get(receipt + "?verify=true").json()
    assert verified["status"] == "shopify_test_paid" and verified["charged_minor"] == 4998
    with rt.store.connection() as db:
        saved = db.execute("SELECT data FROM shopify_test_checkouts").fetchone()[0]
        assert "access-private" not in saved and "invoices" not in saved and "stationery" not in saved
        assert db.execute("SELECT COUNT(*) FROM sandbox_shop_orders").fetchone()[0] == 0
    shop.draft["order"]["transactions"][0]["test"] = False
    assert c.get(receipt + "?verify=true").status_code != 200
    c.cookies.set(COOKIE, rt.store.create_owner_session())
    assert c.get(receipt).status_code == 404
    assert c.get(path, params=params).status_code == 410
    assert len(shop.writes) == 1


@pytest.mark.parametrize("reason", ["live_shop", "changed_price", "quantity", "approval", "scope",
                                    "stale", "source", "unauthorized", "overprivileged"])
def test_checkout_refuses_unverified_changes_before_creating_a_draft(dev, reason):
    c, rt, supplier, shop, path, params, body = dev
    if reason == "live_shop":
        shop.development = False
    if reason == "changed_price":
        supplier.amount = 3000
    if reason == "quantity":
        body["quantity"] = 4
    if reason == "approval":
        body["confirm_test_draft"] = False
    if reason == "scope":
        shop.scopes = "read_orders"
    if reason == "overprivileged":
        shop.scopes += ",write_orders"
    if reason == "stale":
        body["checked_at"] = "older-check"
    if reason == "source":
        supplier.seller = "gid://shopify/Shop/77"
    if reason == "unauthorized":
        shop.before_create = lambda: rt.store.logout(c.cookies.get(COOKIE))
    assert c.post(path, headers=HEADERS, params=params, json=body).status_code >= 400
    assert not shop.writes


@pytest.mark.parametrize("reason", ["not_test", "auth", "real_gateway", "merchant", "substitution",
                                    "tx_amount", "order_amount", "extra", "redirect", "cancelled"])
def test_mismatched_transaction_or_insecure_handoff_never_passes(dev, reason):
    c, _, _, shop, path, params, body = dev
    c.post(path, headers=HEADERS, params=params, json=body).raise_for_status()
    if reason == "redirect":
        shop.draft["invoiceUrl"] = "https://alice-unit.myshopify.com@other.com/invoices/attack"
    else:
        order, tx = shop.pay()
        if reason == "not_test":
            order["test"] = False
        if reason == "auth":
            tx["kind"] = "AUTHORIZATION"
        if reason == "real_gateway":
            tx["gateway"] = "shopify_payments"
        if reason == "merchant":
            shop.development = False
        if reason == "substitution":
            order["lineItems"]["nodes"][0]["sku"] = "other"
        if reason == "tx_amount":
            tx["amountSet"]["presentmentMoney"]["amount"] = "49.99"
        if reason == "order_amount":
            order["currentTotalPriceSet"]["presentmentMoney"]["currencyCode"] = "USD"
        if reason == "extra":
            order["transactions"].append(tx)
        if reason == "cancelled":
            order["cancelledAt"] = "2026-12-12T10:00:00Z"
    result = c.get(path, params=params)
    assert result.status_code >= 400 and "checkout_url" not in result.text
    assert len(shop.writes) == 1


@pytest.mark.parametrize("case", [
    "tag_as_text", "draft_quantity", "order_quantity", "malformed_amount", "pending_capture",
    "unknown_sale", "refund", "duplicate_transaction",
])
def test_receipt_with_inconsistent_types_or_unsettled_money_is_not_final(dev, case):
    client, _, _, shop, path, params, body = dev
    pending = client.post(path, headers=HEADERS, params=params, json=body).raise_for_status().json()
    order, sale = shop.pay()
    if case == "tag_as_text":
        shop.draft["tags"] = "prefix-" + shop.draft["tags"][0]
    elif case == "draft_quantity":
        shop.draft["lineItems"]["nodes"][0]["quantity"] = 2.0
    elif case == "order_quantity":
        order["lineItems"]["nodes"][0]["quantity"] = 2.0
    elif case == "malformed_amount":
        sale["amountSet"]["presentmentMoney"]["amount"] = "4_9.98"
    else:
        extra = dict(sale, id="gid://shopify/OrderTransaction/319")
        if case == "pending_capture":
            extra.update(kind="CAPTURE", status="PENDING")
        elif case == "unknown_sale":
            extra["status"] = "UNKNOWN"
        elif case == "refund":
            extra["kind"] = "REFUND"
        else:
            extra.update(id=sale["id"], status="FAILURE")
        order["transactions"].append(extra)
    response = client.get(path, params=params)
    assert response.status_code == 502
    assert client.get("/api/assistant/purchases/shopify/" + pending["id"]).json()["status"] == "shopify_test_pending"
    assert len(shop.writes) == 1


@pytest.mark.parametrize("result", ["paid_after_failures", "second_sale", "missing", "estimate"])
def test_payment_readback_checks_the_entire_transaction_list(dev, result):
    c, _, _, shop, path, params, body = dev
    pending = c.post(path, headers=HEADERS, params=params, json=body).json()
    order, sale = shop.pay()
    failures = [dict(sale, status="FAILURE", id=f"gid://shopify/OrderTransaction/{k}")
                for k in range(300, 310)]
    order["transactions"] = failures + [sale]
    if result == "second_sale":
        order["transactions"].insert(0, dict(sale, id="gid://shopify/OrderTransaction/311"))
    elif result == "missing":
        order["transactions"] = [sale]
        order["transactionsCount"] = {"count": 2, "precision": "EXACT"}
    elif result == "estimate":
        order["transactions"] = [sale]
        order["transactionsCount"] = {"count": 1, "precision": "AT_LEAST"}
    response = c.get(path, params=params)
    original_order = c.get("/api/assistant/purchases/shopify/" + pending["id"]).json()
    if result == "paid_after_failures":
        assert response.status_code == 200 and response.json()["state"] == "completed"
        assert original_order["status"] == "shopify_test_paid"
    else:
        assert response.status_code == 502
        assert original_order["status"] == "shopify_test_pending"
    assert len(shop.writes) == 1


def test_timeout_finds_only_the_original_dev_draft_and_recovers_after_catalogue_expiry(dev):
    c, rt, _, shop, path, params, body = dev
    shop.lost = True
    assert c.post(path, headers=HEADERS, params=params, json=body).status_code == 502
    pending = c.post(path, headers=HEADERS, params=params, json=body).json()
    assert pending["state"] == "awaiting_test_payment" and len(shop.writes) == 1
    rt.shop_catalogue.close()
    shop.pay()
    receipt = "/api/assistant/purchases/shopify/" + pending["id"]
    assert c.get(receipt + "?verify=true").json()["status"] == "shopify_test_paid"
    assert c.get(receipt).json()["status"] == "shopify_test_paid"
    assert len(shop.writes) == 1


def test_only_an_explicit_fresh_owner_read_can_resume_an_unpaid_test_draft(dev):
    c, rt, _, shop, path, params, body = dev
    shop.lost = True
    assert c.post(path, headers=HEADERS, params=params, json=body).status_code == 502
    rt.shop_catalogue.close()
    listing = c.get("/api/assistant/purchases?kind=shop")
    assert "invoices" not in listing.text
    item, = listing.json()["purchases"]
    receipt = "/api/assistant/purchases/shopify/" + item["id"]
    assert "test_checkout_url" not in c.get(receipt).json()
    check = c.get(receipt + "?verify=true")
    assert check.headers["cache-control"] == "no-store"
    assert check.json()["test_checkout_url"] == shop.draft["invoiceUrl"]
    assert check.json()["status"] == "shopify_test_pending"
    assert "invoices" not in c.get(receipt).text
    with rt.store.connection() as db:
        stored = db.execute("SELECT data FROM shopify_test_checkouts").fetchone()[0]
        assert "invoices" not in stored and shop.draft["id"] in stored
    shop.pay()
    paid = c.get(receipt + "?verify=true")
    assert paid.json()["status"] == "shopify_test_paid"
    assert "test_checkout_url" not in paid.json() and len(shop.writes) == 1


@pytest.mark.parametrize("failure", ["not_custom", "missing", "link", "logout", "price"])
def test_ineligible_or_interrupted_recovery_never_shares_the_invoice(dev, failure):
    c, rt, _, shop, path, params, body = dev
    pending = c.post(path, headers=HEADERS, params=params, json=body).json()
    record = "/api/assistant/purchases/shopify/" + pending["id"]
    line = shop.draft["lineItems"]["nodes"][0]
    if failure == "not_custom":
        line["custom"] = False
    elif failure == "missing":
        line.pop("custom")
    elif failure == "link":
        shop.draft["invoiceUrl"] = "https://other.myshopify.com/408/invoices/private"
    elif failure == "price":
        shop.draft["totalPriceSet"]["presentmentMoney"]["amount"] = "59.98"
    else:
        shop.before_read = lambda: rt.store.logout(c.cookies.get(COOKIE))
    response = c.get(record + "?verify=true")
    assert response.status_code >= 400 and "invoices" not in response.text
    assert len(shop.writes) == 1
