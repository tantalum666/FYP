"""A merchant draft has a scoped, recoverable identity and no payment operation."""

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event

import httpx
import pytest
from fastapi.testclient import TestClient

from desk.app import COOKIE
from desk.shop_guest_checkout import PROTOCOL
from test_shopify_catalogue import catalog, original  # noqa: F401


class Merchant:
    def __init__(self, variant):
        self.variant = variant
        self.calls = []
        self.keys = {}
        self.mutate = lambda row: row
        self.drop = False
        self.on_get = None
        self.on_create = None

    def handle(self, request):
        body = json.loads(request.content)
        params = body["params"]
        name, args = params["name"], params["arguments"]
        assert str(request.url) == "https://mcp.shop.com/" and request.method == "POST"
        assert request.headers["mcp-method"] == "tools/call" and request.headers["mcp-name"] == name
        assert (
            request.headers["mcp-protocol-version"] == PROTOCOL
            and "authorization" not in request.headers
        )
        assert "cookie" not in request.headers and set(params["_meta"]) == {
            "io.modelcontextprotocol/protocolVersion",
            "io.modelcontextprotocol/clientInfo",
            "io.modelcontextprotocol/clientCapabilities",
        }
        assert args["shop"] == "fixture-stationery.myshopify.com"
        self.calls.append((name, deepcopy(args)))
        if name == "create_checkout":
            if self.on_create:
                self.on_create()
            key = args["meta"]["idempotency-key"]
            qty = args["checkout"]["line_items"][0]["quantity"]
            assert args["checkout"] == {
                "line_items": [{"item": {"id": self.variant}, "quantity": qty}],
                "context": {"address_country": "HK"},
            }
            self.keys.setdefault(key, ("signed-original-checkout-" + key, qty))
            ident, qty = self.keys[key]
            if self.drop:
                self.drop = False
                raise httpx.ReadTimeout("lost acknowledgement")
        else:
            assert name == "get_checkout" and set(args) == {"shop", "id"}
            ident, qty = next((i, q) for i, q in self.keys.values() if i == args["id"])
            if self.on_get:
                self.on_get()
        data = {
            "ucp": {"version": "2026-08-25"},
            "id": ident,
            "status": "requires_escalation",
            "currency": "HKD",
            "line_items": [
                {"quantity": qty, "item": {"id": self.variant, "title": "Paper", "price": 2499}}
            ],
            "totals": [
                {"type": "subtotal", "amount": qty * 2499, "display_text": "Products"},
                {"type": "total", "amount": qty * 2499, "display_text": "Current total"},
            ],
            "messages": [
                {
                    "type": "error",
                    "content_type": "text",
                    "code": "delivery_address_required",
                    "content": "Add delivery information.",
                }
            ],
            "links": [
                {
                    "type": "refund_policy",
                    "title": "Refunds",
                    "url": "https://stationery.example.hk/policies/refunds",
                }
            ],
            "continue_url": "https://fixture-stationery.myshopify.com/checkouts/example?key=synthetic-guest-handoff",
            "buyer": {"email": "ignored@example.invalid"},
            "payment": {"instruments": [{"id": "mock-secret-do-not-display"}]},
        }
        return httpx.Response(
            200,
            json={"jsonrpc": "2.0", "id": 1, "result": {"structuredContent": self.mutate(data)}},
        )


@pytest.fixture
def guest(catalog):  # noqa: F811 - pytest resolves the shared fixture by name.
    c, rt, source, _ = catalog
    m = Merchant(source.variant_id)
    rt.shop_catalogue.guest.transport = httpx.MockTransport(m.handle)
    j, path, scope = original(c)
    detail = c.get(path + "/choices/1", params=scope)
    assert detail.json()["guest_checkout_available"] and not m.calls
    return c, rt, source, m, path + "/choices/1/checkout", scope


def open_guest(c, path, scope, **fields):
    return c.post(
        path,
        params=scope,
        headers={"X-Desk-Request": "1"},
        json={"quantity": 2, "currency": "HKD", "unit_minor": 2499, **fields},
    )


def test_order_budget_is_applied_to_the_actual_quantity_before_creating_a_draft(catalog):  # noqa: F811
    client, runtime, shop, _ = catalog
    merchant = Merchant(shop.variant_id)
    runtime.shop_catalogue.guest.transport = httpx.MockTransport(merchant.handle)
    args = {"query": "A5 paper", "quantity": 2, "max_total_minor": 4999, "max_unit_minor": 2600}
    _, path, scope = original(client, args)
    assert shop.calls[0][1]["filters"]["price"] == {"max": 2499}
    path += "/choices/1/checkout"
    assert open_guest(client, path, scope, quantity=3).status_code == 409
    assert not merchant.calls
    assert open_guest(client, path, scope).json()["quantity"] == 2
    assert len(merchant.calls) == 1


def test_guest_read_binds_original_items_key_and_owner_and_leaves_sensitive_fields_out(guest):
    c, rt, _, merchant, path, scope = guest
    assert c.get(path, params=scope | {"quantity": 2}).status_code == 404
    response = open_guest(c, path, scope)
    assert response.status_code == 200, response.text
    catalog_path = path.split("/choices/")[0]
    assert c.get(catalog_path, params=scope).json()["guest_draft"] == {"number": 1, "quantity": 2}
    assert c.get(catalog_path + "/choices/1", params=scope).json()["existing_quantity"] == 2
    j = response.json()
    assert j["status"] == "requires_escalation" and not j["order_confirmed"] and j["quantity"] == 2
    assert [v["amount_minor"] for v in j["totals"]] == [4998, 4998]
    assert (
        j["messages"][0]["content"] == "Add delivery information."
        and j["links"][0]["label"] == "Refunds"
    )
    assert j["continue_url"].endswith("key=synthetic-guest-handoff")
    assert response.headers["cache-control"] == "no-store" and not any(
        x in response.text for x in ["signed-original", "ignored@example", "mock-secret"]
    )
    other = TestClient(c.app)
    other.cookies.set(COOKIE, rt.store.create_owner_session())
    assert other.get(path, params=scope | {"quantity": 2}).status_code == 410
    assert (
        other.post(
            path,
            params=scope,
            headers={"X-Desk-Request": "1"},
            json={"quantity": 2, "currency": "HKD", "unit_minor": 2499},
        ).status_code
        == 410
    )
    assert open_guest(c, path, scope).status_code == 200
    assert c.get(path, params=scope | {"quantity": 2}).json() == j
    assert [k for k, _ in merchant.calls] == ["create_checkout", "get_checkout", "get_checkout"]
    with rt.store.connection() as db:
        saved = " ".join(v[0] for v in db.execute("SELECT result FROM assistant_replies"))
        assert not any(
            x in saved
            for x in ["guest-handoff", "signed-original", "Add delivery information", "4998"]
        )
        assert not db.execute("select count(*) from sandbox_shop_orders").fetchone()[0]


def test_lost_guest_ack_uses_exact_original_operation_and_inquiry_never_creates(guest):
    c, _, _, m, path, scope = guest
    m.drop = True
    assert open_guest(c, path, scope).status_code == 503
    assert c.get(path, params=scope | {"quantity": 2}).status_code == 404
    other = open_guest(c, path, scope)
    assert other.status_code == 200 and len(m.keys) == 1 and m.calls[0] == m.calls[1]


def test_two_concurrent_requests_share_one_unpaid_merchant_checkout(guest):
    c, _, _, merchant, path, scope = guest
    admitted, release = Event(), Event()

    def pause():
        admitted.set()
        assert release.wait(4)

    merchant.on_create = pause
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(open_guest, c, path, scope)
        try:
            assert admitted.wait(3)
            duplicate = open_guest(c, path, scope)
            assert duplicate.status_code == 409 and "SHOP_CHECKOUT_BUSY" in duplicate.text
        finally:
            release.set()
        assert first.result(timeout=5).is_success
    assert open_guest(c, path, scope).is_success
    assert [name for name, _ in merchant.calls] == ["create_checkout", "get_checkout"]


@pytest.mark.parametrize("change", ["seller", "domain", "price", "stock"])
def test_new_or_unavailable_item_never_opens_a_real_seller_checkout(guest, change):
    c, _, source, m, path, scope = guest
    if change == "seller":
        source.seller += "/different"
    if change == "domain":
        source.domain = "other.myshopify.com"
    if change == "price":
        source.amount += 100
    if change == "stock":
        source.stock = False
    assert open_guest(c, path, scope).status_code == 409 and not m.calls


@pytest.mark.parametrize("change", ["title", "variant", "options"])
def test_guest_handoff_stops_on_same_price_product_change(guest, change):
    client, _, shop, merchant, path, scope = guest
    if change == "title":
        shop.title = "Cover for a notebook"
    elif change == "variant":
        shop.variant_title = "B5 red"
    else:
        shop.options = [{"name": "Colour", "label": "Red"}]
    response = open_guest(client, path, scope)
    assert response.status_code == 409 and not merchant.calls
    view = client.get(path.split("/choices/")[0], params=scope).json()
    assert "checked_offer" not in view and view["comparison"]["count"] == 0


@pytest.mark.parametrize(
    "patch,error",
    [
        ({"line_items": []}, 409),
        ({"continue_url": "https://other.example.hk/checkout"}, 502),
        ({"totals": [{"type": "total", "amount": "12"}]}, 502),
        ({"status": "ready_for_complete", "messages": []}, 502),
        ({"links": [{"title": "x", "url": "javascript:void(0)"}]}, 502),
    ],
)
def test_incomplete_or_substituted_merchant_evidence_stays_out_of_the_response(guest, patch, error):
    c, _, _, m, path, scope = guest
    m.mutate = lambda row: row | patch
    reply = open_guest(c, path, scope)
    assert reply.status_code == error and "guest-handoff" not in reply.text


def test_payment_claims_require_original_order_and_merchant_scope_on_reread(guest):
    c, rt, _, m, path, scope = guest
    assert open_guest(c, path, scope).status_code == 200
    query = scope | {"quantity": 2}
    m.mutate = lambda row: row | {"status": "completed"}
    assert not c.get(path, params=query).json()["order_confirmed"]
    m.mutate = lambda row: row | {"status": "completed", "order": {"id": "mock-order-original"}}
    assert c.get(path, params=query).json()["order_confirmed"]
    m.mutate = lambda row: row | {"id": "other-reservation"}
    assert c.get(path, params=query).status_code == 502
    m.mutate = lambda row: row
    m.on_get = lambda: rt.shop_catalogue.close()
    resp = c.get(path, params=query)
    assert resp.status_code == 410 and "guest-handoff" not in resp.text
    assert all(name in {"create_checkout", "get_checkout"} for name, _ in m.calls)
