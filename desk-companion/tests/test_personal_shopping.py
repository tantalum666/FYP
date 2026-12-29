"""Ground budget choices, rechecks and payment status using the existing Shopify boundaries."""

import json
from uuid import uuid4

import pytest

from desk.personal_plans.preferences import Preference
from desk.shopify_catalog_provider import CatalogPage
import test_personal_plans as planning
from test_personal_plans import card, decide, read, send
from test_shopify_catalogue import catalog, send as chat  # noqa: F401
from test_shopify_development import dev, HEADERS  # noqa: F401

w = planning.w


@pytest.mark.parametrize("by_voice", [False, True])
def test_list_item_number_rechecks_original_and_can_go_back(catalog, by_voice):  # noqa: F811
    import asyncio
    from desk.app import COOKIE
    from test_voice_offer_continuity import spoken

    c, runtime, supplier, model = catalog
    model.next_calls = [
        (
            "prepare_owner_plan",
            {
                "kind": "shopping",
                "items": [{"query": "A5 notebook", "quantity": 2}, {"query": "pencil case"}],
            },
        )
    ]
    result = chat(c, "list", "列出要采购的笔记本和笔袋，只走测试").json()
    p = result["personal_plan"]
    cid = result["conversation_id"]
    assert len(p["items"]) == 2
    model.next_calls = []
    if by_voice:
        active = asyncio.run(
            spoken(
                runtime,
                {"kind": "owner", "session": c.cookies[COOKIE]},
                cid,
                "先看看第二项",
                [("prepare_owner_plan", {"kind": "item", "number": 2})],
            )
        )
        assert active["type"] == "catalogue_review"
    else:
        active = chat(c, "check", "帮我买第二件", conversation_id=cid).json()
    assert active["catalog_handle"]["token"] == p["items"][1]["token"]
    assert active["catalog_handle"]["query"]["test_checkout"]
    assert [name for name, _ in supplier.calls].count("get_product") == 1
    restored = chat(c, "back", "回到刚才的购物清单", conversation_id=cid).json()
    assert restored["personal_plan"]["id"] == p["id"]
    assert restored["personal_plan"]["expires"] == p["expires"]
    assert len(supplier.calls) == 3
    supplier.amount += 600
    changed = chat(c, "first", "核对第一项", conversation_id=cid).json()
    assert "价格" in changed["message"]
    stale = chat(c, "stale", "回到购物清单", conversation_id=cid).json()
    assert "重新比价" in stale["message"] and "personal_plan" not in stale
    with runtime.store.connection() as db:
        assert db.execute("SELECT COUNT(*) FROM shopify_test_checkouts").fetchone()[0] == 0


def offer(name, price, **values):
    return {
        "offer": dict(
            title=name,
            variant="XL",
            seller=name,
            currency="HKD",
            amount_minor=price,
            available=True,
        )
        | values
    }


def test_storage_capacity_is_not_a_delivery_address():
    from desk.shopify_catalog_provider import CatalogQuery

    assert CatalogQuery(query="Kingston 128 GB USB flash drive")
    for words in ("128 King Fai Drive", "1 TB hard drive 12 Main Street", "128 GB Main Drive"):
        with pytest.raises(ValueError):
            CatalogQuery(query=words)


def test_one_goal_schedules_and_prices_materials_without_sharing_event_data(w, monkeypatch):  # noqa: F811
    seen = []

    def lookup(q, language):
        seen.append(q.model_dump(exclude_none=True))
        return CatalogPage(
            [offer("Drive" if q.query == "128GB USB drive" else "Cable", 4900)], 1, None
        )

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", lookup)
    w.model.next_calls = [
        (
            "prepare_owner_plan",
            dict(
                kind="project",
                title="私人项目演示",
                sessions=3,
                day="2030-04-26",
                period="morning",
                budget_hkd=200,
                items=[{"query": "128GB USB drive"}, {"query": "USB C HDMI cable"}],
            ),
        )
    ]
    p = card(w, "给王老师演示私人项目，排三段准备，帮我比价 U 盘和转接线，两百港币以内。只走测试。")
    assert len(p["events"]) == 3 and len(p["items"]) == 2 and p["subtotal_minor"] == 9800
    assert len(p["steps"]) == 5
    assert sorted(a["query"] for a in seen) == ["128GB USB drive", "USB C HDMI cable"]
    assert all(
        set(a) == {"country", "currency", "quantity", "query", "test_checkout"} for a in seen
    )
    assert "王老师" not in str(seen) and "私人" not in str(seen) and "2030" not in str(seen)
    s = decide(w, p, calendar=True)
    assert len(s["steps"]) == 5
    r = card(w, "换到下午")
    assert r["test_only"] and len(r["steps"]) == 5
    assert len(seen) == 2 and r["items"] == p["items"]
    changed = decide(w, r, calendar=True)
    assert changed["task_id"] == s["task_id"] and len(changed["steps"]) == 5
    fresh = card(w, "重新比价")
    assert len(seen) == 4
    assert fresh["items"][0]["token"] != r["items"][0]["token"]
    assert all(a["test_checkout"] for a in seen)


def test_invented_purchase_cannot_accompany_meal(w, monkeypatch):  # noqa: F811
    def forbidden(*args):
        pytest.fail("No merchant call was requested.")

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", forbidden)
    w.model.next_calls = [
        ("prepare_owner_plan", dict(kind="meal", day="2030-04-25", items=[{"query": "cake"}]))
    ]
    p = card(w, "下周四晚上，跟几位朋友吃饭，帮忙看看有哪些时间段合适。")
    assert p["kind"] == "meal" and not p["items"]


def test_repricing_after_display_expiry_does_not_reuse_a_seller(w, monkeypatch):  # noqa: F811
    from datetime import timedelta

    current = ["original"]

    def lookup(q, language):
        return CatalogPage([offer(current[0], 2500)], 1, None)

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", lookup)
    w.model.next_calls = [
        ("prepare_owner_plan", dict(kind="shopping", items=[{"query": "notebook"}]))
    ]
    p = card(w, "列一份购买笔记本的清单")
    assert p["items"][0]["seller"] == "original"
    current[0] = "new"
    w.now += timedelta(minutes=12)
    w.rt.personal_plans.tick()
    old = w.rt.personal_plans.reviews[p["id"]]
    assert old.draft.task is None and not old.draft.items and not old.draft.summary
    decide(w, p, status=409)
    fresh = card(w, "重新核对安排", personal_control=dict(id=p["id"], action="refresh"))
    assert fresh["items"][0]["seller"] == "new"
    assert fresh["items"][0]["token"] != p["items"][0]["token"]


@pytest.mark.parametrize(
    "budget,expect,over", [(130, 13000, False), (120, 11000, False), (100, 11000, True)]
)
def test_single_budget_for_approved_variants_and_cheaper_fallback(
    w, monkeypatch, budget, expect, over
):
    preference = Preference(category="tshirt", size="XL", color="White", brand="Tin")
    w.rt.memory.create(preference.body(), uuid4().hex)
    received = []

    def lookup(q, language):
        received.append(q)
        if q.query == "T-shirt":
            return CatalogPage(
                [offer("Tin", 3000), offer("Other", 2000), offer("Closed", 1, available=False)],
                3,
                None,
            )
        return CatalogPage([offer("Drive", 7000), offer("Mixed", 1, currency="USD")], 2, None)

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", lookup)
    w.model.next_calls = [
        (
            "prepare_owner_plan",
            dict(
                kind="shopping",
                budget_hkd=budget,
                items=[{"query": "T-shirt", "quantity": 2}, {"query": "128 GB USB drive"}],
            ),
        )
    ]
    result = card(w, f"购物清单一起算，两件T恤加一个128GB 的U盘，合计预算{budget}港币，只做测试")
    assert result["subtotal_minor"] == expect and result["over"] == over
    assert result["minimum_minor"] == 11000 and result["complete"]
    assert result["items"][0]["seller"] == ("Tin" if budget == 130 else "Other")
    assert all(q.test_checkout and "Tin" not in q.query for q in received)
    assert sorted((q.query, q.color, q.size) for q in received) == [
        ("128 GB USB drive", None, None),
        ("T-shirt", "White", "XL"),
    ]
    saved = decide(w, result)
    assert read(w, saved)["status"] == "todo"
    with w.rt.store.connection() as db:
        data = db.execute("SELECT brief FROM personal_arrangements").fetchone()[0]
        assert "Tin" not in data and "Drive" not in data and "token" not in data
    review = card(w, "按原条件查价", personal_control=dict(id=saved["id"], action="resume"))
    assert review["test_only"] and review["replacing"]
    item = send(w, "核对第一项", personal_control=dict(id=review["id"], action="item", number=1))
    assert item["catalog_handle"]["query"]["test_checkout"]
    assert item["catalog_handle"]["token"] == review["items"][0]["token"]


def test_unavailable_or_different_currency_never_counted_as_free(w, monkeypatch):  # noqa: F811
    def lookup(q, language):
        return CatalogPage(
            [offer("Pen", 3200)] if q.query == "Pen" else [offer("No HKD", 100, currency="USD")],
            1,
            None,
        )

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", lookup)
    w.model.next_calls = [
        ("prepare_owner_plan", dict(kind="shopping", items=[{"query": "Pen"}, {"query": "Bag"}]))
    ]
    r = send(w, "书包和文具一起列购物清单")
    assert not r["personal_plan"]["complete"]
    assert r["personal_plan"]["subtotal_minor"] == 3200
    assert "算不出整单总价" in r["message"]


def test_ordinary_search_applies_defaults_without_leaking_memory_to_seller(catalog):  # noqa: F811
    c, rt, shop, model = catalog
    pref = Preference(category="tshirt", color="White", size="XL", brand="OwnerOnly")
    rt.memory.create(pref.body(), uuid4().hex)
    shop.options = [dict(name="Color", label="White"), dict(name="Size", label="XL")]
    a = chat(c, "search", "查真实商品 T-shirt", public_shop_query={"query": "T-shirt"}).json()
    assert a["catalog_handle"]["query"]["size"] == "XL" and "XL" in a["message"]
    assert "OwnerOnly" not in str(shop.calls)
    b = chat(
        c,
        "override",
        "查真实商品 T-shirt 这次要黑色 M",
        public_shop_query={"query": "T-shirt", "size": "M", "color": "Black"},
    ).json()
    assert (
        b["catalog_handle"]["query"]["color"] == "Black"
        and b["catalog_handle"]["query"]["size"] == "M"
    )
    assert rt.memory.active_facts()[0]["body"] == pref.body()


def test_collated_receipts_distinguish_draft_paid_and_changed_without_writing_again(dev):  # noqa: F811
    c, rt, _, shop, path, params, body = dev
    assert (
        c.post(path, headers=HEADERS, params=params, json=body).json()["state"]
        == "awaiting_test_payment"
    )

    def check():
        result = chat(c, uuid4().hex, "核实我的订单", **params).json()
        assert result["kind"] == "personal_plan", result
        text = json.dumps(result, ensure_ascii=False)
        assert not any(
            word in text
            for word in (
                "invoices/private",
                "gid://",
                "OrderTransaction",
                "#1034",
                "access-private",
            )
        )
        assert len(shop.writes) == 1
        return result["personal_plan"]["orders"][0]

    assert check()["status"] == "shopify_test_pending"
    shop.pay()
    verified = check()
    assert verified["status"] == "shopify_test_paid" and verified["charged_minor"] == 4998
    shop.draft["order"]["transactions"][0]["test"] = False
    assert check()["status"] == "unverified"
