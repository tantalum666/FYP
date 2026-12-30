"""The human-confirmed Zinc MCP flow with a fully local HTTP protocol fixture."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
from uuid import uuid4

import httpx
import pytest

from desk.app import COOKIE
from desk.merchant_sites import zinc_guest
from test_marketplace_orders import harness
from test_merchant_checkout import login
from test_owner_checkout import begin, get, ref


class GuestShop:
    """Fixtures for tools and hosted checkout, with no secrets, seller identity or card details."""

    template = "<!doctype html><title>Test order card</title>"
    payment_id = "pay_test_fixture_78415"
    pay_url = "https://checkout.stripe.com/g/pay/cs_test_fixtureOnly"
    changed = None
    on_init = None
    wait = False
    reply_lost = False
    status = "requires_action"

    def __init__(self):
        self.calls = []
        self.writes = []
        self.authorizations = {}
        self.order_id = str(uuid4())
        self.order = {}
        self.hold = 0
        self.cap = 0

    def call(self, name, args):
        self.calls.append(name)
        if name == "prepare-order":
            (item,) = args["products"]
            assert set(args) == {"products"} and set(item) == {
                "title",
                "url",
                "price_cents",
                "quantity",
            }
            amount = item["price_cents"] * item["quantity"]
            tax = (amount + 5) // 10
            self.cap = amount + tax + 900
            self.hold = self.cap + 100
            line = {k: item[k] for k in ("url", "quantity", "title")}
            self.order = dict(products=[line], max_price=self.cap)
            confirmation = "test-app-" + uuid4().hex
            self.authorizations[confirmation] = deepcopy(self.order)
            overall = dict(
                environment="live",
                guest=True,
                can_place=True,
                products=[item],
                max_price_cents=self.cap,
                max_price_display="USD",
                ship_to_summary="",
                quote=dict(
                    listed_price_cents=amount,
                    estimated_tax_cents=tax,
                    shipping_cents=699,
                    order_fee_cents=100,
                    estimated_total_cents=amount + tax + 799,
                    hold_cents=self.hold,
                    tax_rate=0.1,
                    tax_basis="assumed",
                    shipping_basis="standard",
                    cap_basis="derived",
                ),
            )
            answer = dict(
                structuredContent=overall,
                content=[],
                _meta=dict(
                    ui={"resourceUri": zinc_guest.CARD},
                    confirmation=confirmation,
                    order=deepcopy(self.order),
                ),
            )
        elif name == "place-order":
            assert self.authorizations.pop(args["confirmation"]) == args["order"]
            self.writes.append(deepcopy(args))
            if self.reply_lost:
                raise httpx.ReadTimeout("lost after claim")
            answer = dict(
                structuredContent=dict(
                    status=self.status,
                    order_id=None,
                    max_price_cents=self.cap,
                    payment=self.payment(),
                )
            )
        elif name == "get-payment-status":
            assert args == dict(payment_id=self.payment_id)
            answer = dict(structuredContent=self.payment())
        elif name == "get-order":
            assert args == dict(order_id=self.order_id)
            (line,) = self.order["products"]
            url = line["url"]
            payment = self.cap - 201
            answer = dict(
                structuredContent=dict(
                    environment="live",
                    prices_withheld=False,
                    order=dict(
                        id=self.order_id,
                        is_trial=False,
                        item_urls=[url],
                        items=[dict(url=url, title=line["title"], image=None)],
                        item_count=line["quantity"],
                        max_price_cents=self.cap,
                        status="in_progress" if self.wait else "order_placed",
                        total_cents=payment,
                        merchant_order_ids=["fixture-sale-6790"],
                        error=None,
                        error_type=None,
                    ),
                    items=[dict(**line, status="ordered", variant=None, cancellation_reason=None)],
                    ship_to={"name": "do-not-show-this-name"},
                    price_breakdown=dict(
                        subtotal_cents=payment - 799,
                        tax_cents=100,
                        shipping_cents=699,
                        fees_cents=0,
                        discount_cents=0,
                        total_cents=payment,
                        currency="USD",
                    ),
                )
            )
        else:
            raise AssertionError(name)
        if self.changed:
            self.changed(name, answer)
        return answer

    def payment(self):
        return dict(
            payment_id=self.payment_id,
            status=self.status,
            order_id=self.order_id if self.status == "placed" else None,
            pay_url=self.pay_url if self.status == "requires_action" else None,
            expires_at=None,
            failure=None,
            hold_cents=self.hold,
        )

    def handle(self, r):
        assert str(r.url) == zinc_guest.ENDPOINT and r.method == "POST"
        assert "authorization" not in r.headers and "cookie" not in r.headers
        packet = json.loads(r.content)
        name = packet["method"]
        params = packet["params"]
        if name == "initialize":
            if self.on_init:
                self.on_init()
            result = dict(protocolVersion="2025-11-25", serverInfo={"name": "zinc"})
        elif name == "notifications/initialized":
            return httpx.Response(202)
        elif name == "resources/read":
            assert params == {"uri": zinc_guest.CARD}
            result = dict(
                contents=[dict(uri=zinc_guest.CARD, mimeType=zinc_guest.MIME, text=self.template)]
            )
        else:
            assert name == "tools/call"
            result = self.call(params["name"], params["arguments"])
        body = json.dumps(dict(jsonrpc="2.0", id=packet["id"], result=result))
        return httpx.Response(
            200,
            headers={"Content-Type": "text/event-stream"},
            content="event: message\ndata: " + body + "\n\n",
        )


def install(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_ZINC_GUEST_CHECKOUT", "1")
    app, c, rt, demo, provider, _ = harness(tmp_path, monkeypatch)
    external = GuestShop()
    rt.site_offers.guest.api.transport = httpx.MockTransport(external.handle)
    path, _, view = begin(c)
    return app, c, rt, demo, external, path, view


def preview(c, path, view):
    quote = c.post(path + "/guest/review", json=ref(view)).raise_for_status().json()
    a = quote["estimate"]
    return ref(view) | dict(
        review=quote["review"],
        total=a["total"],
        hold=a["hold"],
        confirmation=quote["app"]["result"]["_meta"]["confirmation"],
        accepts_us_only=True,
    )


def test_original_status_is_checked_again_after_card_and_desk_restart(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from desk.app import create_app
    from test_nuitee_card import NOW

    app, c, rt, demo, shop, path, view = install(tmp_path, monkeypatch)
    check = preview(c, path, view)
    assert shop.calls == ["prepare-order"] and not demo.posts and view["can_quote"]
    response = c.get("/api/assistant/site-offers/zinc/confirm-card")
    assert (
        response.status_code == 200
        and "sandbox allow-scripts" in response.headers["content-security-policy"]
    )
    assert "allow-same-origin" not in response.headers["content-security-policy"]
    for patch in [
        dict(total=1),
        dict(hold=1),
        dict(units=4),
        dict(confirmation="other-review-token"),
        dict(accepts_us_only=False),
        dict(accepts_us_only=1),
        dict(version=99),
        dict(order=shop.order),
        dict(payment_url=shop.pay_url),
    ]:
        assert c.post(path + "/guest/approve", json=check | patch).status_code >= 400, patch.keys()
    assert not shop.writes
    with ThreadPoolExecutor(2) as ex:
        answers = list(ex.map(lambda _: c.post(path + "/guest/approve", json=check), range(2)))
    assert sorted(x.status_code for x in answers) == [200, 409]
    body = next(r.json() for r in answers if r.is_success)
    assert body["payment_url"] == shop.pay_url and body["record"]["status"] == "payment_due"
    assert len(shop.writes) == 1
    assert (
        c.post(path + "/record", json=ref(body["record"]) | dict(action="store")).status_code == 409
    )
    with rt.store.connection() as db:
        stored = db.execute(
            "SELECT data from site_offer_reviews WHERE id=?", (view["id"],)
        ).fetchone()[0]
    assert all(x not in stored for x in [check["confirmation"], shop.payment_id, shop.pay_url])
    other = create_app(
        tmp_path / "desk",
        password="fixture",
        scheduler=False,
        clock=lambda: NOW,
        connector_configs=(),
    )
    restored = TestClient(other, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    restored.cookies.update(c.cookies)
    other.state.runtime.site_offers.guest.api.transport = httpx.MockTransport(shop.handle)
    selected = get(restored, view["id"]).json()
    assert "checkout.stripe.com" not in str(selected)
    pending = (
        restored.post(path + "/guest/check", json=ref(selected["owner_checkout"]))
        .raise_for_status()
        .json()
    )
    assert pending["payment_url"] == shop.pay_url
    shop.status = "placed"
    shop.wait = True
    p = restored.post(path + "/guest/check", json=ref(pending["record"])).raise_for_status().json()
    assert "payment_url" not in p and p["record"]["status"] == "provider_check"
    shop.wait = False
    done = restored.post(path + "/guest/check", json=ref(p["record"])).raise_for_status().json()
    assert done["record"]["status"] == "placed"
    assert done["record"]["provider_result"]["total"] == shop.cap - 201
    assert "do-not-show" not in str(done) and len(shop.writes) == 1
    history = get(restored, view["id"]).json()
    assert history["charged_minor"] is None and history["verified_at"] is None
    shop.order_id = str(uuid4())
    assert restored.post(path + "/guest/check", json=ref(done["record"])).status_code == 409
    assert len(shop.writes) == 1


def test_before_approval_scope_expiry_takeover_and_wrong_prices(tmp_path, monkeypatch):
    app, c, rt, demo, shop, path, view = install(tmp_path, monkeypatch)
    shop.changed = lambda _, r: r["structuredContent"]["quote"].update(estimated_total_cents=9)
    assert c.post(path + "/guest/review", json=ref(view)).status_code == 409
    shop.changed = lambda _, r: r["_meta"]["order"]["products"][0].update(quantity=9)
    assert c.post(path + "/guest/review", json=ref(view)).status_code == 409
    shop.changed = None
    first = preview(c, path, view)
    second = preview(c, path, view)
    assert login(app).post(path + "/guest/approve", json=second).status_code == 404
    assert c.post(path + "/guest/approve", json=first).status_code == 409
    assert c.post(path + "/record", json=ref(view) | dict(action="store")).is_success
    assert c.post(path + "/guest/approve", json=second).status_code == 409
    assert not shop.writes and not demo.posts


def test_repeat_after_ambiguous_provider_dispatch_never_calls_place_again(tmp_path, monkeypatch):
    app, c, rt, demo, shop, path, view = install(tmp_path, monkeypatch)
    approval = preview(c, path, view)
    shop.reply_lost = True
    result = c.post(path + "/guest/approve", json=approval).raise_for_status().json()
    assert result["record"]["status"] == "provider_check" and "payment_url" not in result
    assert c.post(path + "/guest/approve", json=approval).status_code == 409
    assert c.post(path + "/guest/check", json=ref(result["record"])).status_code == 409
    assert len(shop.writes) == 1


def test_revoked_login_before_dispatch_cannot_create_payment(tmp_path, monkeypatch):
    app, c, rt, demo, shop, path, view = install(tmp_path, monkeypatch)
    approval = preview(c, path, view)
    shop.on_init = lambda: rt.store.logout(c.cookies[COOKIE])
    assert c.post(path + "/guest/approve", json=approval).status_code == 403
    assert not shop.writes


@pytest.mark.parametrize(
    "url",
    [
        "http://checkout.stripe.com/c/pay/x",
        "https://checkout.stripe.com.evil.example/c/pay/x",
        "https://checkout.stripe.com@elsewhere.test/c/pay/x",
        "https://checkout.stripe.com/other",
    ],
)
def test_provider_cannot_send_payment_to_another_site(url):
    with pytest.raises(zinc_guest.DomainError):
        zinc_guest.pay_url(url)


@pytest.mark.parametrize("route", ["g", "c"])
def test_stripe_hosted_checkout_routes_require_a_session(route):
    url = f"https://checkout.stripe.com/{route}/pay/cs_test_onlyFixture#open"
    assert zinc_guest.pay_url(url) == url
    for part in ("cs_test_a/../../other", "invalid", "cs_test_abc%2Fslash", "cs_test_aaaaaa/path"):
        with pytest.raises(zinc_guest.DomainError):
            zinc_guest.pay_url(f"https://checkout.stripe.com/{route}/pay/" + part)
