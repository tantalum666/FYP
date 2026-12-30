"""An original listing and amount can be remembered without claiming a retailer charge."""

from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import pytest

from desk.app import create_app
from desk.merchant_sites.marketplace import listing
from test_marketplace_orders import harness, EBAY, SHOPEE, ASIN
from test_merchant_checkout import PATH, login
from test_market_flight_conversation import send
from test_nuitee_card import NOW


def start(tmp_path, monkeypatch, *, shared=False):
    _, c, rt, seller, model, _ = harness(tmp_path, monkeypatch)
    if shared:
        rt.shared_desk = object()
    return c, rt, seller, model


def list_item(c, words="去 eBay 找两个 128GB 的 U盘", key="ask", chat=None):
    r = send(c, words, key, chat)
    view = r["site_review"]
    item = view["offers"][0]
    body = dict(
        conversation_id=r["conversation_id"],
        action="handoff",
        number=1,
        version=view["version"],
        item=listing(item["url"]).identity,
        units=view["query"]["quantity"],
    )
    return PATH + view["id"], body


def begin(c, **kw):
    path, body = list_item(c, **kw)
    view = c.post(path, json=body).raise_for_status().json()
    record = view["owner_checkout"]
    assert record["status"] == "chosen"
    return path, body, record


def ref(record):
    return dict(
        version=record["version"],
        item=record["item"],
        units=record["selected"]["units"],
        task_id=record["task_id"],
    )


def pay(record, **kw):
    return (
        ref(record)
        | dict(
            action="reported", actual_minor=2510, actual_units=2, currency="USD", order_tail="4q8a"
        )
        | kw
    )


def get(c, ident):
    return c.get("/api/assistant/purchases/owner_checkout/" + ident)


@pytest.mark.parametrize(
    "url,currency", [("https://www.amazon.com/dp/" + ASIN, "USD"), (EBAY, "USD"), (SHOPEE, "SGD")]
)
def test_durable_owner_record_is_not_a_demo_or_a_verified_charge(
    tmp_path, monkeypatch, url, currency
):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    path, request, record = begin(c, words="帮我买两个，我自己付款 " + url)
    assert record["url"] == listing(url).url and record["currency"] == currency
    assert not record["can_quote"] and not model.creations
    assert c.post(path, json=request).status_code == 409
    assert c.post(path, json=request | {"action": "test"}).status_code == 409
    opened = (
        c.post(path + "/record", json=ref(record) | {"action": "store"}).raise_for_status().json()
    )
    assert opened["status"] == "at_store" and "report" not in opened
    assert c.post(path + "/record", json=pay(record)).status_code == 409
    posted = pay(opened, currency=currency)
    with ThreadPoolExecutor(2) as parallel:
        results = list(parallel.map(lambda _: c.post(path + "/record", json=posted), range(2)))
    assert sorted(x.status_code for x in results) == [200, 409]
    report = get(c, record["id"]).json()
    assert report["status"] == "reported" and report["verified_at"] is None
    assert report["charged_minor"] is report["held_minor"] is report["approved_minor"] is None
    assert not report["can_verify"] and report["reported_minor"] == 2510
    assert report["owner_checkout"]["report"]["order_tail"] == "4Q8A"
    denied = c.get("/api/assistant/purchases/owner_checkout/" + record["id"] + "?verify=true")
    assert denied.status_code == 409
    rows = c.get("/api/assistant/purchases?kind=shop").json()["purchases"]
    assert len(rows) == 1 and "order_tail" not in str(rows)
    assert not c.get("/api/assistant/purchases?kind=hotels").json()["purchases"]
    assert not shop.posts and not shop.reads


def test_unknown_no_repeat_cancel_and_correct_changed_total(tmp_path, monkeypatch):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    path, request, initial = begin(c)
    assert initial["selected"]["unit_minor"] == 1255
    first = ref(initial)
    for fields in [
        dict(actual_minor=True),
        dict(actual_minor=0),
        dict(currency="XXX"),
        dict(order_tail="1234567812345678"),
        dict(actual_units=-1),
        dict(payment_method="saved"),
        dict(item="ebay/US/123456788"),
    ]:
        assert c.post(path + "/record", json=pay(initial, **fields)).status_code >= 400
    doubtful = c.post(path + "/record", json=first | {"action": "unsure"}).raise_for_status().json()
    assert c.post(path + "/record", json=ref(doubtful) | {"action": "store"}).status_code == 409
    other, params = list_item(c, "买两个 " + EBAY, key="again")
    assert c.post(other, json=params).json()["error"]["code"] == "MARKET_ALREADY_OPEN"
    change = pay(doubtful, actual_minor=3350)
    assert c.post(path + "/record", json=change).status_code == 409
    final = (
        c.post(path + "/record", json=change | {"accept_change": True}).raise_for_status().json()
    )
    assert final["report"]["amount_minor"] == 3350 and not final["can_quote"]
    assert c.post(path + "/record", json=ref(final) | {"action": "store"}).status_code == 409
    fix = pay(final, actual_minor=3366, currency="HKD", actual_units=1)
    assert c.post(path + "/record", json=fix).status_code == 409
    paid = c.post(path + "/record", json=fix | {"accept_change": True}).raise_for_status().json()
    assert paid["report"]["amount_minor"] == 3366 and paid["report"]["currency"] == "HKD"
    correction = pay(paid, actual_minor=3366, currency="HKD", actual_units=1, accept_change=True)
    for bad in (-200, 3367, True):
        assert (
            c.post(path + "/record", json=correction | {"returned_minor": bad}).status_code >= 400
        )
    paid = (
        c.post(path + "/record", json=correction | {"returned_minor": 3366})
        .raise_for_status()
        .json()
    )
    summary = get(c, paid["id"]).json()
    assert summary["reported_returned"] == 3366 and not summary.get("refund_minor")
    assert not summary.get("charged_minor") and not summary.get("verified_at")
    off = c.post(path + "/record", json=ref(paid) | {"action": "unpaid"}).raise_for_status().json()
    assert off["status"] == "unpaid" and not off.get("report") and not shop.posts
    assert c.post(other, json=params).status_code == 200


def test_buyer_record_requires_login_epoch_and_scope_after_restart(tmp_path, monkeypatch):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    path, request, initial = begin(c)
    app = create_app(
        tmp_path / "desk",
        password="fixture",
        scheduler=False,
        connector_configs=(),
        clock=lambda: NOW,
    )
    client = TestClient(app, base_url="https://testserver", headers={"X-Desk-Request": "1"})
    client.cookies.update(c.cookies)
    assert get(client, initial["id"]).json()["owner_checkout"] == initial
    other = login(app)
    assert get(other, initial["id"]).status_code == 404
    assert other.post(path + "/record", json=ref(initial) | {"action": "take"}).status_code == 404
    assert client.post(path + "/record", json=pay(initial, task_id="wrong")).status_code >= 400
    with rt.store.connection(write=True) as db:
        db.execute("UPDATE personal_settings SET epoch=epoch+1 WHERE id=1")
    assert get(client, initial["id"]).status_code == 404
    assert client.post(path + "/record", json=pay(initial)).status_code >= 400
    assert not shop.posts


def test_shared_desk_takeover_supersedes_earlier_editor(tmp_path, monkeypatch):
    app, c, rt, shop, provider, key = harness(tmp_path, monkeypatch)
    rt.shared_desk = object()
    path, request, record = begin(c)
    phone = login(app)
    visible = get(phone, record["id"]).json()["owner_checkout"]
    assert visible["can_take"] and not visible["editable"]
    assert phone.post(path + "/record", json=pay(visible)).status_code == 403
    moved = (
        phone.post(path + "/record", json=ref(visible) | {"action": "take"})
        .raise_for_status()
        .json()
    )
    assert c.post(path + "/record", json=pay(record)).status_code == 409
    assert c.post(path + "/record", json=pay(moved)).status_code == 403
    assert phone.post(path + "/record", json=pay(moved)).status_code == 200
    assert get(c, record["id"]).json()["status"] == "reported"
    assert not shop.posts


def test_rehearsal_cannot_become_live_and_return_utterance_never_sets_paid(tmp_path, monkeypatch):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    url, pick = list_item(c, "在eBay测试买两个 " + EBAY)
    assert c.post(url, json=pick).status_code == 409
    path, request, initial = begin(c, words="买两个 " + EBAY, key="original")
    for i, words in enumerate(
        ("我已经付了", "我在 eBay 付款完成了", "我付完了，帮我记一下", "I just paid")
    ):
        r = send(c, words, "follow" + str(i), request["conversation_id"])
        assert r["kind"] == "purchase_history" and r["purchase_filter"] == "shop", words
    assert get(c, initial["id"]).json()["status"] == "chosen"
    assert not shop.posts and not model.creations


def test_owner_handoff_follows_selection_and_cannot_rewrite_opened_store(tmp_path, monkeypatch):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    path, stale = list_item(c)
    chat = stale["conversation_id"]
    focus = send(c, "选第二个吧", "focus", chat)["site_review"]
    assert focus["focus"] == 2 and focus["version"] > stale["version"]
    assert c.post(path, json=stale).status_code == 409
    first = send(c, "我想亲自结账", "self", chat)["site_review"]["owner_checkout"]
    assert first["item"].endswith("234567890123")
    updated = send(c, "换第一个吧", "switch", chat)["site_review"]["owner_checkout"]
    assert updated["url"] == EBAY
    current = send(c, "改成三件", "qty", chat)["site_review"]["owner_checkout"]
    assert current["selected"]["units"] == 3 and current["url"] == EBAY
    assert c.post(path + "/record", json=ref(first) | {"action": "store"}).status_code == 409
    assert c.post(path + "/record", json=ref(updated) | {"action": "store"}).status_code == 409
    opened = (
        c.post(path + "/record", json=ref(current) | {"action": "store"}).raise_for_status().json()
    )
    assert "核对购买记录" in send(c, "换第二款吧", "other", chat)["message"]
    assert get(c, opened["id"]).json()["owner_checkout"] == opened
    assert not shop.posts and len(model.creations) == 1


def test_rephrased_selection_uses_current_offer_and_not_a_second_search(tmp_path, monkeypatch):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    path, request, old = begin(c)
    chat = request["conversation_id"]
    changed = send(c, "我还是换第二个吧", "spoken", chat)["site_review"]
    assert changed["owner_checkout"]["item"].endswith("234567890123")
    assert len(model.creations) == 1
    model.next_calls = [
        (
            "review_current_offer",
            {"action": "inspect", "category": "product", "number": 1, "quantity": 19},
        )
    ]
    picked = send(c, "我中意的是排在最前面那款，就它吧", "indirect", chat)
    assert "review_current_offer" in {t["name"] for t in model.creations[-1]["agent"]["tools"]}
    assert picked["site_review"]["owner_checkout"]["url"] == EBAY
    assert picked["site_review"]["owner_checkout"]["selected"]["units"] == 2
    assert c.post(path + "/record", json=ref(old) | {"action": "store"}).status_code == 409
    assert not shop.posts


def test_single_return_resumes_only_matching_open_record_and_duplicate_does_not_create_one(
    tmp_path, monkeypatch
):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    _, request, first = begin(c)
    other, body = list_item(c, "去 eBay 买两个 " + EBAY, "another")
    view = c.get(other, params={"conversation_id": body["conversation_id"]}).json()
    assert view["offers"][0]["open_record"] == first["id"]
    assert c.post(other, json=body).status_code == 409
    result = send(c, "我付完了，帮我记下", "back", body["conversation_id"])
    assert result["purchase_record"] == first["id"]
    _, _, second = begin(c, words="买两个 " + SHOPEE, key="different")
    assert not send(c, "我已付款", "many", request["conversation_id"]).get("purchase_record")
    assert (
        send(c, "我在 Shopee 付款完成了", "one", request["conversation_id"])["purchase_record"]
        == second["id"]
    )
    assert not shop.posts


@pytest.mark.parametrize("words", ["算了", "我不买了", "用测试卡"])
def test_dismiss_or_switch_before_checkout_invalidates_original(tmp_path, monkeypatch, words):
    c, rt, shop, model = start(tmp_path, monkeypatch)
    path, request, prior = begin(c)
    response = send(c, words, "decision", request["conversation_id"])
    if words == "用测试卡":
        assert (
            response["site_review"]["market_test"] and response["site_review"]["state"] == "review"
        )
        assert get(c, prior["id"]).status_code == 404
    else:
        assert get(c, prior["id"]).json()["status"] == "unpaid"
    assert c.post(path + "/record", json=ref(prior) | {"action": "store"}).status_code >= 400
    assert not shop.posts
