"""The account's defaults are reversible and cannot leak into gifts or one-off lists."""

import json
import pytest
from desk.personal_plans.preferences import Preference
from test_shopify_catalogue import catalog, send as chat  # noqa: F401
from test_personal_plans import w, card, decide  # noqa: F401
from test_personal_shopping import CatalogPage, offer


@pytest.mark.parametrize(
    "words",
    [
        "给朋友买件 T 恤，别套我的尺码",
        "It's a present for my sister. Find a T-shirt.",
        "这次不要用我平时的偏好，找件 T 恤",
    ],
)
def test_gift_does_not_pick_owner_size_or_brand(catalog, words):  # noqa: F811
    c, rt, shop, model = catalog
    pref = Preference(category="tshirt", size="XL", color="White", brand="OwnerOnly")
    rt.memory.create(pref.body(), "p")
    model.next_calls = [("public_shop_search", {"query": "T-shirt"})]
    reply = chat(c, "gift", words).json()
    query = reply["catalog_handle"]["query"]
    assert not ({"size", "color"} & set(query))
    assert "OwnerOnly" not in str(shop.calls) + str(reply)
    mine = chat(c, "mine", "给我自己买一件 T 恤", public_shop_query={"query": "T-shirt"}).json()
    assert mine["catalog_handle"]["query"]["size"] == "XL"
    assert len(rt.memory.active_facts()) == 1


def test_opt_out_project_survives_reschedule_and_is_not_learned(w):  # noqa: F811
    w.rt.memory.create(Preference(category="project", period="morning", minutes=60).body(), "pref")
    w.model.next_calls = [
        ("prepare_owner_plan", {"kind": "project", "sessions": 2, "day": "2030-04-26"})
    ]
    p = card(w, "这次别套我平时的偏好，帮我安排下周五前两次准备。")
    assert not p["applied"]
    decide(w, p, calendar=True)
    changed = card(w, "改到下午")
    assert not changed["applied"]


def test_mixed_list_retains_recipient_scope_across_saves(w, monkeypatch):  # noqa: F811
    captured = []
    w.rt.memory.create(Preference(category="tshirt", size="XL", color="White").body(), "p")
    w.rt.memory.create(Preference(category="shoes", size="42").body(), "s")

    def search(q, lang):
        captured.append(q.model_dump(exclude_none=True))
        return CatalogPage([offer("Item", 1800)], 1, None)

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", search)
    w.model.next_calls = [
        (
            "prepare_owner_plan",
            {
                "kind": "shopping",
                "items": [
                    {"query": "T-shirt", "size": "M", "skip_defaults": True},
                    {"query": "shoes"},
                ],
            },
        )
    ]
    a = card(w, "T 恤是帮同事挑的 M，另一双鞋我自己要。都放购物清单去比价。")
    assert len(captured) == 2

    def by_query():
        return {q["query"]: q for q in captured}

    assert by_query()["T-shirt"]["size"] == "M" and "color" not in by_query()["T-shirt"]
    assert by_query()["shoes"]["size"] == "42"
    assert "skip_defaults" not in json.dumps(captured)
    decide(w, a)
    assert card(w, "重新比价")["complete"]
    assert "color" not in by_query()["T-shirt"] and len(captured) == 4
    with w.rt.store.connection() as db:
        from desk.personal_plans.patterns import chosen

        row = db.execute("SELECT * FROM personal_arrangements").fetchone()
        assert "tshirt" not in chosen(row)


def test_gift_quantity_continuation_does_not_reapply_owners_defaults(catalog):  # noqa: F811
    client, rt, feed, model = catalog
    rt.memory.create(Preference(category="tshirt", size="XL", color="White", brand="OwnerOnly").body(), "me")
    model.next_calls = [("public_shop_search", {"query": "T-shirt"})]
    gift = chat(client, "gift", "给朋友买件 T 恤，不按我的习惯选").json()
    again = chat(client, "two", "两件", conversation_id=gift["conversation_id"]).json()
    assert again["catalog_handle"]["query"]["quantity"] == 2
    assert not ({"size", "color"} & set(again["catalog_handle"]["query"]))
    assert "attributes" not in feed.calls[-1][1]["filters"]
    assert "OwnerOnly" not in str(again)
    # An independent new request, even in this login, uses the owner's preferences again.
    mine = chat(client, "me-next", "给我自己看看", public_shop_query={"query": "T-shirt"}).json()
    assert mine["catalog_handle"]["query"]["size"] == "XL"
