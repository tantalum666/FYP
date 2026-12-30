"""A test charge must be the hosted merchant's original and cannot create a live purchase."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import date
import hashlib
import hmac
import json
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
import stripe

from test_marketplace_orders import harness, PROMPT
from test_merchant_checkout import PATH
from test_market_flight_conversation import send
from test_owner_checkout import begin, get, ref


class Value:
    def __init__(self, data):
        self.d = data

    def to_dict(self):
        return deepcopy(self.d)


class Gateway:
    def __init__(self):
        self.account = "acct_sandboxExample"
        self.id = "cs_test_Example0123456789"
        self.line_items = self
        self.client = SimpleNamespace(
            checkout=SimpleNamespace(sessions=self),
            charges=self,
            payment_intents=self,
            refunds=self,
        )
        self.api_calls = []
        self.created = []
        self.checkout = {}
        self.lost = False

    def merchant(self):
        return self.client, self.account, date(2099, 1, 1)

    def create(self, *, params, options):
        assert "payment_method_types" not in params and params["mode"] == "payment"
        assert params["adaptive_pricing"] == {"enabled": False}
        assert not any(
            k in params for k in ("customer", "customer_email", "shipping_address_collection")
        )
        assert params["integration_identifier"].startswith("alice_test_")
        assert (
            params["success_url"]
            == params["cancel_url"]
            == "http://127.0.0.1:8832/checkout-test-return"
        )
        assert params["client_reference_id"] == params["metadata"]["alice_trial"]
        assert params["payment_intent_data"]["metadata"] == params["metadata"]
        assert params["client_reference_id"] in options["idempotency_key"]
        assert not self.created
        self.created.append(params)
        (line,) = params["line_items"]
        assert line["quantity"] == 1 and line["price_data"]["unit_amount"] == 1255
        assert line["price_data"]["currency"] == "usd"
        self.checkout = dict(
            id=self.id,
            object="checkout.session",
            mode="payment",
            status="open",
            payment_status="unpaid",
            livemode=False,
            amount_total=1255,
            currency="usd",
            metadata=params["metadata"],
            client_reference_id=params["client_reference_id"],
            url="https://checkout.stripe.com/g/pay/" + self.id,
        )
        self.line = dict(currency="usd", quantity=1, price={"unit_amount": 1255}, amount_total=1255)
        if self.lost:
            raise stripe.APIConnectionError("test outage")
        return Value(self.checkout)

    def finish(self):
        self.checkout.update(
            status="complete", url=None, payment_status="paid", payment_intent="pi_fixture"
        )
        self.intent = dict(
            id="pi_fixture",
            object="payment_intent",
            livemode=False,
            currency="usd",
            amount=1255,
            amount_received=1255,
            metadata=self.checkout["metadata"],
            latest_charge="ch_fixture",
            status="succeeded",
        )
        self.charge = dict(
            id="ch_fixture",
            object="charge",
            livemode=False,
            currency="usd",
            status="succeeded",
            paid=True,
            captured=True,
            amount=1255,
            amount_captured=1255,
            amount_refunded=0,
            refunded=False,
            disputed=False,
            payment_intent="pi_fixture",
        )
        self.refunds = []

    def retrieve(self, key):
        self.api_calls.append(key)
        if key == self.id:
            return Value(self.checkout)
        if key == "pi_fixture":
            return Value(self.intent)
        if key == "ch_fixture":
            return Value(self.charge)
        raise AssertionError("Wrong payment reference")

    def list(self, key=None, *, params):
        if key == self.id:
            return Value(dict(has_more=False, data=[self.line]))
        if "created" in params:
            assert key is None and params["limit"] == 50
            assert params["created"]["lte"] - params["created"]["gte"] == 150
            return Value(
                dict(has_more=False, data=[dict(client_reference_id="unrelated"), self.checkout])
            )
        assert params["charge"] == self.charge["id"]
        return Value(dict(has_more=False, data=self.refunds))


def init(tmp_path, monkeypatch, *, no_zinc=False):
    key = tmp_path / "webhook"
    key.write_text("whsec_" + "z" * 34)
    key.chmod(0o600)
    monkeypatch.setenv("DESK_MARKET_STRIPE_TEST_PROFILE", str(tmp_path / "enrolled"))
    monkeypatch.setenv("DESK_MARKET_STRIPE_TEST_WEBHOOK_FILE", str(key))
    app, _, rt, demo, provider, _ = harness(tmp_path, monkeypatch)
    c = TestClient(
        app,
        base_url="http://127.0.0.1:8832",
        headers={"X-Desk-Request": "1"},
        client=("127.0.0.1", 45678),
    )
    c.post("/api/session", json=dict(username="owner", password="fixture")).raise_for_status()
    fixture = Gateway()
    if no_zinc:
        rt.site_offers.providers["market_test"].path = None
    monkeypatch.setattr(rt.site_offers.card_test, "available", lambda now: True)
    monkeypatch.setattr(rt.site_offers.card_test, "merchant", fixture.merchant)
    chat = send(c, PROMPT, "source")["conversation_id"]
    view = send(c, "第一款", "select", chat)["site_review"]
    assert view["trial_offer"]["amount"] == 1255 and view["selected"]["total_minor"] == 2500
    body = dict(
        test_checkout=True,
        conversation_id=chat,
        task_id=None,
        version=view["version"],
        total=1255,
        currency="USD",
        item="ebay/US/" + view["selected"]["item_code"],
        units=1,
    )
    return c, fixture, demo, PATH + view["id"] + "/trial/", body, rt, key


def test_switch_untouched_owner_handoff_to_stripe_without_shipping_demo(tmp_path, monkeypatch):
    c, g, demo, _, _, _, _ = init(tmp_path, monkeypatch, no_zinc=True)
    path, request, owner = begin(c, key="regular-first")
    chat = request["conversation_id"]
    response = send(c, "用测试卡", "trial-instead", chat)
    trial = response["site_review"]
    assert trial["trial_offer"]["amount"] == 2510
    assert not trial["can_simulate"] and trial["selected"]["units"] == 2
    assert c.post(path + "/record", json=ref(owner) | {"action": "store"}).status_code >= 400
    assert not demo.posts and not g.created


def test_shared_service_never_advertises_or_starts_the_local_test_merchant(tmp_path, monkeypatch):
    (
        c,
        g,
        demo,
        path,
        body,
        rt,
        _,
    ) = init(tmp_path, monkeypatch)
    rt.shared_desk = object()
    current = c.get(
        path.removesuffix("/trial/"), params={"conversation_id": body["conversation_id"]}
    )
    assert "trial_offer" not in current.raise_for_status().json()
    assert c.post(path + "start", json=body).status_code == 409
    assert not demo.posts and not g.created


def test_recover_original_session_after_lost_creation_and_no_zinc(tmp_path, monkeypatch):
    c, g, demo, path, body, rt, key = init(tmp_path, monkeypatch, no_zinc=True)
    g.lost = True
    draft = c.post(path + "start", json=body).raise_for_status().json()["record"]
    assert draft["status"] == "trial_checking" and len(g.created) == 1
    reply = c.post(path + "check", json=ref(draft)).raise_for_status().json()
    assert reply["payment_url"].endswith(g.id) and reply["record"]["status"] == "trial_due"
    g.finish()
    final = c.post(path + "check", json=ref(reply["record"])).raise_for_status().json()
    assert final["record"]["status"] == "trial_paid" and len(g.created) == 1 and not demo.posts


def test_recheck_and_idempotent_charge_and_refund_read(tmp_path, monkeypatch):
    c, g, demo, path, body, rt, _ = init(tmp_path, monkeypatch)
    for patch in [
        dict(units=2),
        dict(version=1),
        dict(total=2500),
        dict(currency="SGD"),
        dict(test_checkout=1),
        dict(test_checkout=False),
        dict(task_id="other"),
        dict(item="amazon/US/B012345678"),
    ]:
        assert c.post(path + "start", json=body | patch).status_code >= 400, patch
    assert not g.created
    with ThreadPoolExecutor(2) as workers:
        replies = list(workers.map(lambda _: c.post(path + "start", json=body), range(2)))
    assert sorted(r.status_code for r in replies) == [200, 409]
    pending = next(r.json()["record"] for r in replies if r.status_code == 200)
    assert pending["status"] == "trial_due" and not pending["can_quote"]
    original = c.post(path + "check", json=ref(pending)).raise_for_status().json()
    assert original["payment_url"].endswith(g.id)
    assert len(g.created) == 1 and not demo.posts
    assert (
        c.post(path[:-6] + "record", json=ref(pending) | {"action": "reported"}).status_code >= 400
    )
    initial = ref(original["record"])
    # No redirect, model, or manual entry attests a Stripe charge.
    assert c.get("/checkout-test-return").status_code == 200
    assert get(c, pending["id"]).json()["status"] == "trial_due"
    g.finish()
    g.charge["captured"] = False
    assert c.post(path + "check", json=initial).status_code == 409
    g.charge["captured"] = True
    done = c.post(path + "check", json=initial).raise_for_status().json()
    assert "payment_url" not in done and done["record"]["trial"]["captured"] == 1255
    detail = get(c, pending["id"]).json()
    assert detail["provider"] == "stripe_trial" and not detail["charged_minor"]
    assert detail["trial_captured"] == 1255 and detail["status"] == "trial_paid"
    g.charge.update(amount_refunded=1255, refunded=True)
    query = ref(done["record"])
    assert c.post(path + "check", json=query).status_code == 409
    g.refunds = [
        dict(
            id="re_test",
            amount=1255,
            status="succeeded",
            currency="usd",
            livemode=False,
            charge="ch_fixture",
            payment_intent="pi_fixture",
        )
    ]
    refunded = c.post(path + "check", json=query).raise_for_status().json()["record"]
    assert refunded["status"] == "trial_refunded" and refunded["trial"]["refunded"] == 1255
    with rt.store.connection() as db:
        raw = db.execute(
            "SELECT data FROM site_offer_reviews WHERE id=?", (pending["id"],)
        ).fetchone()[0]
    assert g.id not in raw and "stripe.com" not in raw
    assert len(g.created) == 1


def test_signed_event_recovers_lost_creation_without_reposting(tmp_path, monkeypatch):
    c, g, demo, path, body, rt, key = init(tmp_path, monkeypatch)
    g.lost = True
    raw = c.post(path + "start", json=body).raise_for_status().json()["record"]
    assert raw["status"] == "trial_checking" and len(g.created) == 1
    assert c.post(path + "start", json=body).status_code == 409
    g.finish()

    def deliver(live=False, bad=False):
        payload = json.dumps(
            dict(
                id="evt_demo",
                object="event",
                type="checkout.session.completed",
                livemode=live,
                data=dict(object=g.checkout),
            )
        ).encode()
        now = int(time.time())
        sig = hmac.new(
            key.read_bytes() if not bad else b"other",
            str(now).encode() + b"." + payload,
            hashlib.sha256,
        ).hexdigest()
        return c.post(
            "/integrations/market-test-events",
            headers={"Stripe-Signature": f"t={now},v1={sig}"},
            content=payload,
        )

    assert deliver(bad=True).status_code == 400 and deliver(live=True).status_code == 400
    assert get(c, raw["id"]).json()["status"] == "trial_checking"
    assert deliver().status_code == 200
    assert deliver().status_code == 200
    assert get(c, raw["id"]).json()["trial_captured"] == 1255
    assert len(g.created) == 1 and not demo.posts and g.api_calls.count("ch_fixture") == 2


def test_mismatch_in_any_original_payment_object_fails_closed(tmp_path, monkeypatch):
    c, g, demo, path, body, rt, key = init(tmp_path, monkeypatch)
    draft = c.post(path + "start", json=body).raise_for_status().json()["record"]
    g.finish()
    for target, field, wrong in [
        (g.checkout, "id", "cs_test_other123"),
        (g.checkout, "client_reference_id", "other"),
        (g.checkout, "livemode", True),
        (g.checkout, "amount_total", 1256),
        (g.line, "quantity", False),
        (g.intent, "amount_received", 1254),
        (g.intent, "currency", "sgd"),
        (g.intent, "livemode", True),
        (g.charge, "amount_captured", 1256),
        (g.charge, "disputed", True),
        (g.charge, "paid", False),
        (g.charge, "livemode", True),
        (g.charge, "payment_intent", "pi_mismatch"),
    ]:
        previous = target[field]
        target[field] = wrong
        assert c.post(path + "check", json=ref(draft)).status_code == 409, field
        target[field] = previous
    g.account = "acct_otherAccount"
    assert c.post(path + "check", json=ref(draft)).status_code == 409
    assert len(g.created) == 1
