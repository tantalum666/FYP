"""An owner can browse, edit and pay one original cart without trusting a stale price."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import timedelta
from threading import Event

import pytest

from desk.app import COOKIE
from desk.calendar import iso
from desk.commerce_review import ReviewDecision
from desk.shop_checkout.service import ShopOrders
from desk.shop_checkout.terms import ShopReviewRef
from desk.shop_checkout.cart_changes import BasketChange, changed_basket
from desk.store import DomainError
from test_conversation_shop_checkout import send
import test_shop_basket as basket_suite
from woo_basket_fixture import PEN, TISSUES


desk = basket_suite.desk


def compare(client, model, budget=4000, key="catalogue"):
    model.next_calls = [
        (
            "sandbox_shop_search",
            {"search": "", "quantity": 1, "currency": "HKD", "budget_minor": budget},
        )
    ]
    result = send(client, key, "看看测试商店有哪些商品，先比较含运费的价格。").json()
    assert result["kind"] == "shopping_order", result
    order = result["shopping_order"]
    assert order["state"] == "choosing" and order["catalogue"]["budget_minor"] == budget
    assert [(o["sku"], o["total_minor"]) for o in order["alternatives"]] == [
        (TISSUES, 1200),
        (PEN, 2500),
        ("FYP-QA-PEN-RED", 2500),
    ]
    assert all(o["shipping_minor"] == 800 for o in order["alternatives"])
    return result["conversation_id"], order


def select_pen(client, model, budget=4000):
    chat, offered = compare(client, model, budget)
    result = send(client, "pick-pen", "选择第2项", chat, offered).json()
    assert (
        result["shopping_order"]["state"] == "quoted"
        and result["shopping_order"]["review_minor"] == 2500
    )
    return chat, result["shopping_order"]


def change(client, model, chat, key, message, arguments, order=None):
    model.next_calls = [("sandbox_shop_revise", arguments)]
    response = send(client, key, message, chat, order)
    response.raise_for_status()
    return response.json()


def test_browse_edit_then_one_real_checkout_reference(desk):
    c, _, woo, model = desk
    chat, old = select_pen(c, model)
    args = {"changes": [{"action": "add", "product": TISSUES, "quantity": 2}]}
    edited = change(c, model, chat, "add-tissues", "再加两包纸巾，预算不变。", args, old)[
        "shopping_order"
    ]
    assert edited["id"] == old["id"] and edited["version"] > old["version"]
    assert edited["review_minor"] == 3300 and edited["previous"]["terms"]["total_minor"] == 2500
    assert edited["quote"]["terms"]["shipping_minor"] == 800 and not woo.orders
    duplicate = send(c, "add-tissues", "再加两包纸巾，预算不变。", chat, old).json()[
        "shopping_order"
    ]
    assert duplicate == edited
    assert send(c, "obsolete-price", "确认支付 HK$25.00", chat, old).status_code == 409
    assert not woo.posts
    paid = send(c, "one-purchase", "确认支付 HK$33.00", chat, edited).json()["shopping_order"]
    assert (
        paid["state"] == "completed"
        and paid["receipt"]["charged_minor"] == 3300
        and len(woo.orders) == 1
    )


def test_unstated_higher_budget_cannot_release_the_previous_quote(desk):
    c, _, woo, model = desk
    chat, old = select_pen(c, model, 3000)
    args = {
        "changes": [{"action": "add", "product": TISSUES, "quantity": 2}],
        "currency": "HKD",
        "budget_minor": 4000,
    }
    blocked = change(c, model, chat, "too-high", "再加两包纸巾，预算不变。", args, old)[
        "shopping_order"
    ]
    assert (
        blocked["state"] == "edit_unavailable"
        and blocked["unavailable_reason"] == "SHOP_OVER_BUDGET"
    )
    assert blocked["review_minor"] is None and not woo.orders
    assert send(c, "old-budget-payment", "确认支付 HK$25.00", chat, old).status_code == 409
    raised = change(
        c,
        model,
        chat,
        "real-budget",
        "把预算调到四十港元。",
        {"currency": "HKD", "budget_minor": 4000},
    )["shopping_order"]
    assert raised["state"] == "quoted" and raised["review_minor"] == 3300
    assert len(raised["quote"]["terms"]["items"]) == 2 and not woo.posts


def test_same_total_substitution_and_empty_cart_require_current_state(desk):
    c, _, woo, model = desk
    chat, old = select_pen(c, model)
    args = {
        "changes": [
            {"action": "remove", "product": PEN},
            {"action": "add", "product": "FYP-QA-PEN-RED", "quantity": 1},
        ]
    }
    red = change(c, model, chat, "different-colour", "把蓝笔换成一支红笔。", args)["shopping_order"]
    assert (
        red["review_minor"] == old["review_minor"]
        and red["quote"]["terms"]["sku"] == "FYP-QA-PEN-RED"
    )
    assert send(c, "same-price-old-sku", "确认支付 HK$25.00", chat, old).status_code == 409
    cleared = change(
        c,
        model,
        chat,
        "clear-unpaid",
        "红笔也不要了，移除它。",
        {"changes": [{"action": "remove", "product": "FYP-QA-PEN-RED"}]},
    )["shopping_order"]
    assert cleared["state"] == "cancelled" and cleared["id"] == red["id"] and not woo.orders


def test_transient_reprice_can_recover_without_adding_twice(desk, monkeypatch):
    c, _, woo, model = desk
    chat, old = select_pen(c, model)
    args = {"changes": [{"action": "add", "product": TISSUES, "quantity": 2}]}
    with monkeypatch.context() as patch:

        def offline(_):
            raise DomainError("SHOP_PROVIDER_UNAVAILABLE", 503)

        patch.setattr(woo, "quote", offline)
        wait = change(c, model, chat, "network-edit", "再加两包纸巾。", args, old)["shopping_order"]
        assert wait["state"] == "edit_unavailable" and not woo.posts
    models = len(model.requests)
    current = send(c, "recover-price", "重新核对这份购物清单", chat, wait).json()["shopping_order"]
    assert current["review_minor"] == 3300 and len(model.requests) == models
    assert (
        send(c, "network-edit", "再加两包纸巾。", chat, old).json()["shopping_order"][
            "review_minor"
        ]
        == 3300
    )


def test_editor_is_scoped_and_cannot_pay_with_a_bare_confirmation(desk):
    c, _, woo, model = desk
    chat, old = select_pen(c, model)
    ref = {"id": old["id"], "version": old["version"], "amount_minor": old["review_minor"]}
    response = c.post(
        "/api/assistant/messages",
        headers={"X-Operation-Id": "editing-not-authority", "X-Desk-Request": "1"},
        json={
            "message": "确认付款",
            "conversation_id": chat,
            "basket_edit_target": ref,
            "language": "zh",
        },
    )
    assert response.json()["error"] == "SHOP_EDIT_NOT_PAYMENT" and not woo.orders
    who = {"kind": "owner", "session": c.cookies[COOKIE]}
    owner = c.app.state.runtime.voice.conversations.entries[chat]
    service = c.app.state.runtime.shop_orders
    with service.store.connection() as db:
        before = db.execute(
            "select data from sandbox_shop_orders where id=?", (old["id"],)
        ).fetchone()[0]
    result = service.revise(
        BasketChange.model_validate(
            {"changes": [{"action": "subtract", "product": "no such product", "quantity": 1}]}
        ),
        "absent-line",
        who,
        owner,
        "去掉一支不存在的笔",
    )
    assert (
        result["state"] == "edit_unavailable"
        and result["unavailable_reason"] == "SHOP_EDIT_ITEM_NOT_FOUND"
    )
    assert old["id"] in before and not woo.posts


def test_legacy_single_cart_maintains_its_cap_and_original_sku():
    old = {
        "state": "quoted",
        "request": {"currency": "HKD", "budget_minor": 3000},
        "quote": {"name": "Desk pen", "terms": {"product_id": 88, "sku": "OLD-PEN", "quantity": 1}},
    }
    args = BasketChange.model_validate(
        {"changes": [{"action": "set", "product": "Desk pen", "quantity": 2}]}
    )
    result, _ = changed_basket(deepcopy(old), args, "Make that two.")
    assert [(i.product, i.quantity) for i in result.requested_items()] == [("OLD-PEN", 2)]
    assert result.budget_minor == 3000


def test_edit_releases_old_approval_before_the_merchant_responds(desk, monkeypatch):
    client, runtime, woo, model = desk
    chat_id, original = select_pen(client, model)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.entries[chat_id]
    service = runtime.shop_orders
    # A second service instance opens independent transactions on the shared DB.
    other = ShopOrders(runtime)
    other.provider = woo
    started, finish = Event(), Event()
    merchant_quote = woo.quote

    def hold_reprice(query):
        started.set()
        assert finish.wait(8)
        return merchant_quote(query)

    monkeypatch.setattr(woo, "quote", hold_reprice)
    args = BasketChange.model_validate(
        {"changes": [{"action": "add", "product": TISSUES, "quantity": 2}]}
    )
    review = ReviewDecision(
        id=original["id"], version=original["version"], amount_minor=2500, action="confirm"
    )
    with ThreadPoolExecutor(max_workers=1) as pool:
        edit = pool.submit(service.revise, args, "delayed-reprice", owner, chat, "再加两包纸巾")
        try:
            assert started.wait(8)
            observed = other.read(original["id"], other.owner(owner), chat_id)
            assert observed["state"] == "revising" and observed["review_minor"] is None
            with pytest.raises(DomainError) as stale:
                other.decide(review, owner, chat_id)
            assert stale.value.code == "SHOP_REVIEW_CHANGED" and not woo.orders
        finally:
            finish.set()
        assert edit.result(timeout=8)["review_minor"] == 3300


def test_active_cart_wins_over_old_quotes_and_two_active_carts_require_selection(desk):
    client, runtime, woo, model = desk
    chat_id, original = select_pen(client, model)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    service, chat = runtime.shop_orders, runtime.voice.conversations.entries[chat_id]
    row = service._get(original["id"], service.owner(owner), chat_id)
    first = deepcopy(row["quote"])
    current = service.attach(first, "second-quote", owner, chat)
    request = BasketChange(recheck=True)
    with pytest.raises(DomainError) as unclear:
        service.revise(request, "which-cart", owner, chat, "重新核价")
    assert unclear.value.code == "SHOP_SELECT_EDITABLE_BASKET"
    row["expires"] = iso(runtime.store.clock() - timedelta(seconds=1))
    service._save(row)
    chosen = service.revise(request, "active-cart", owner, chat, "重新核价")
    assert chosen["id"] == current["id"] and not woo.orders
    foreign_owner = {"kind": "owner", "session": runtime.store.create_owner_session()}
    stolen_ref = ShopReviewRef(id=chosen["id"], version=chosen["version"], amount_minor=2500)
    with pytest.raises(DomainError) as foreign:
        service.revise(request, "other-login", foreign_owner, chat, "重新核价", stolen_ref)
    assert foreign.value.code == "CONVERSATION_SCOPE_CHANGED" and not woo.orders


def test_incomplete_edit_stays_held_and_paid_basket_never_adds_another_order(desk):
    client, _, woo, model = desk
    chat, old = select_pen(client, model)
    message = change(
        client,
        model,
        chat,
        "unknown-item",
        "把不存在的铅笔减掉一支",
        {"changes": [{"action": "subtract", "product": "unknown-pencil", "quantity": 1}]},
        old,
    )
    held = message["shopping_order"]
    assert held["state"] == "edit_unavailable" and held["needs_edit_details"]
    assert (
        send(client, "unresolved-reprice", "重新核对这份购物清单", chat, held).json()[
            "shopping_order"
        ]
        == held
    )
    corrected = change(
        client,
        model,
        chat,
        "clarified-item",
        "说错了，我要加两包纸巾",
        {"changes": [{"action": "add", "product": TISSUES, "quantity": 2}]},
        held,
    )["shopping_order"]
    assert corrected["id"] == old["id"] and corrected["review_minor"] == 3300
    paid = send(client, "paid-original", "确认支付 HK$33.00", chat, corrected).json()[
        "shopping_order"
    ]
    assert paid["state"] == "completed"
    after = change(
        client,
        model,
        chat,
        "amend-paid",
        "给原单加一包纸巾",
        {"changes": [{"action": "add", "product": TISSUES, "quantity": 1}]},
    )
    assert after["error"] == "SHOP_BASKET_ALREADY_PAID" and len(woo.orders) == 1


def test_enrolled_daily_shop_reuses_auth_and_scope_without_a_language_model(desk, monkeypatch):
    client, runtime, woo, model = desk

    def submit(key, body):
        return client.post(
            "/api/assistant/messages",
            headers={"X-Desk-Request": "1", "X-Operation-Id": key},
            json=body,
        )

    browse = {"message": "逛逛商店", "language": "zh", "classroom_query": "browse_shop"}
    snapshot = client.get("/api/workspace").json()
    assert not snapshot.get("classroom_commerce")
    assert snapshot["test_purchases"] == {"shop": True, "flights": False}
    with monkeypatch.context() as off:
        off.setattr(runtime.shop_orders, "enabled", False)
        assert submit("unenrolled-shop", browse).status_code == 403
        assert not client.get("/api/workspace").json()["test_purchases"]["shop"]
    ordinary = submit("ordinary-test-store", {"message": "逛逛测试商店", "language": "zh"})
    assert ordinary.json()["shopping_order"]["state"] == "choosing" and not model.requests
    response = submit("guided-browse", browse)
    response.raise_for_status()
    chat = response.json()["conversation_id"]
    initial = response.json()["shopping_order"]
    assert initial["state"] == "choosing" and len(initial["alternatives"]) == 3
    current = send(client, "guided-select", "选择第2项", chat, initial).json()["shopping_order"]
    assert {item["sku"] for item in current["catalogue_items"]} == {PEN, TISSUES, "FYP-QA-PEN-RED"}
    assert all(set(item) == {"name", "sku"} for item in current["catalogue_items"])
    replay = submit("guided-browse", browse).json()
    assert replay["conversation_id"] == chat and replay["shopping_order"] == current
    edit = {
        "conversation_id": chat,
        "message": "加购两包纸巾，预算调整到 HK$34.00",
        "language": "zh",
        "basket_edit_target": {
            "id": current["id"],
            "version": current["version"],
            "amount_minor": 2500,
        },
        "basket_change": {
            "changes": [{"action": "add", "product": TISSUES, "quantity": 2}],
            "currency": "HKD",
            "budget_minor": 3400,
        },
    }
    revised = submit("guided-edit", edit).json()["shopping_order"]
    assert (
        revised["id"] == current["id"]
        and revised["review_minor"] == 3300
        and revised["budget_minor"] == 3400
    )
    assert submit("guided-edit", edit).json()["shopping_order"] == revised
    assert not model.requests and not woo.orders
    assert submit("mixed-input", {**edit, "classroom_query": "browse_shop"}).status_code == 409
    client.cookies.set(COOKIE, runtime.store.create_owner_session())
    assert submit("guided-browse", browse).status_code == 404
    assert not model.requests and not woo.orders


def test_filtering_catalogue_uses_original_scope_and_invalidates_old_choices(desk):
    client, runtime, woo, model = desk
    chat, menu = compare(client, model)

    def submit(key, query, ref):
        return client.post(
            "/api/assistant/messages",
            headers={"X-Desk-Request": "1", "X-Operation-Id": key},
            json={
                "message": "比较商店报价",
                "language": "zh",
                "conversation_id": chat,
                "catalogue_filter": {
                    "review": {"id": ref["id"], "version": ref["version"], "amount_minor": None},
                    "query": query,
                },
            },
        )

    reads = len(model.requests)
    query = {"search": "Stationery", "quantity": 1, "currency": "HKD", "budget_minor": 2499}
    no = submit("under-limit", query, menu).json()["shopping_order"]
    assert (
        not no["alternatives"]
        and no["id"] == menu["id"]
        and no["unavailable_reason"] == "SHOP_OVER_BUDGET"
    )
    assert send(client, "outdated-choice", "选择第1项", chat, menu).status_code == 409
    priced = submit("include-pens", {**query, "budget_minor": 2500}, no).json()["shopping_order"]
    assert {o["sku"] for o in priced["alternatives"]} == {PEN, "FYP-QA-PEN-RED"} and priced[
        "id"
    ] == menu["id"]
    assert (
        submit("include-pens", {**query, "budget_minor": 2500}, no).json()["shopping_order"]
        == priced
    )
    chosen = send(client, "select-filtered", "选择第1项", chat, priced).json()["shopping_order"]
    assert chosen["state"] == "quoted" and chosen["review_minor"] == 2500
    assert submit("cannot-replace-checkout", query, priced).status_code == 409
    assert len(model.requests) == reads and not woo.orders
