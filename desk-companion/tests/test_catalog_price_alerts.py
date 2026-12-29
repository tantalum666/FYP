"""A buyer may choose to refresh their query, never a cached seller or a checkout."""

from datetime import timedelta
import json

from fastapi.testclient import TestClient
import pytest

from desk.app import COOKIE
from desk.price_watches import PriceWatches
from test_shopify_catalogue import catalog, send, original  # noqa: F401
from test_commerce_price_watches import approval, nudge_count, setup_watch, ROOT

HEADERS = {"X-Desk-Request": "1"}


def search(c, **changes):
    result, _, params = original(
        c, {"query": "A5 notebook", "country": "HK", "currency": "HKD", "quantity": 2, **changes}
    )
    return result["catalog_handle"]["token"], params


@pytest.mark.parametrize(
    "words",
    [
        "价格低于四十港元的话就通知我",
        "低于四十港元才通知我，先别买。",
        "唔好買，低過四十港元就同我講",
        "Don't buy yet, notify me when it drops below HK$40.",
    ],
)
def test_conversational_watch_is_just_a_draft_until_confirmed(catalog, words):  # noqa: F811
    c, rt, provider, _ = catalog
    token, params = search(c)
    response = send(c, "goal", words, **params)
    assert response.is_success
    result = response.json()
    assert result["kind"] == "price_watches"
    assert result["watch_draft"] == {"kind": "catalog", "source_id": token, "ceiling_minor": 3999}
    assert len(provider.calls) == 1
    data = c.get(ROOT).json()
    assert not data["watches"]
    record = next(x for x in data["sources"] if x["id"] == token)
    assert (
        record["kind"] == "catalog"
        and "A5 notebook" in record["label"]
        and "× 2" in record["label"]
    )


def test_delivery_inclusive_request_never_becomes_a_subtotal_target():
    from desk.price_watches import draft, requested_target

    value = draft(("product", "a" * 32), "到手价低于40港元就提醒我", True)
    assert value["watch_draft"]["requires_amount"]
    assert "ceiling_minor" not in value["watch_draft"]
    assert not requested_target("先别买，低于40港币时也别提醒我")
    assert not requested_target("do not notify me below HK$40")


def test_alert_unit_price_uses_the_original_quantity_and_does_not_guess_room_totals(catalog):  # noqa: F811
    from desk.price_watches import draft

    client, _, provider, _ = catalog
    token, params = search(client)
    result = send(client, "unit", "每本低于一百港元就通知我，别下单。", **params).json()
    assert result["watch_draft"] == {
        "kind": "catalog",
        "source_id": token,
        "quantity": 2,
        "unit_minor": 9999,
        "ceiling_minor": 19998,
    }
    room = draft(("hotel", "a" * 32), "每晚低于一百港元就通知我", True)
    assert room["watch_draft"]["requires_amount"] and "ceiling_minor" not in room["watch_draft"]
    assert not client.get(ROOT).json()["watches"] and len(provider.calls) == 1


def test_existing_watch_status_follows_the_login_without_polling_or_repeating_a_draft(
    catalog, monkeypatch  # noqa: F811
):
    client, runtime, provider, model = catalog
    token, _ = search(client)
    watch = setup_watch(client, "catalog", token, 4500)
    original = tuple(provider.calls)
    model.next_calls = [("price_alert_status", {})]
    model.final = "A made-up payment confirmation"
    result = send(client, "watch-paraphrase", "之前说好的，帮我盯的那几样东西怎么样啦？").json()
    assert result["kind"] == "price_watches", result
    assert "1 项" in result["message"] and "核价" in result["message"]
    assert "watch_draft" not in result and token not in result["message"] and not result["saved"]
    assert len(model.creations) == 1
    monkeypatch.setattr(runtime.price_watches, "_allowed", lambda db: (False, False))
    status = send(client, "watch-plain", "价格提醒进度").json()
    assert "暂停" in status["message"] and len(model.creations) == 1
    assert tuple(provider.calls) == original
    assert client.get(ROOT).json()["background"] == "off"
    other = TestClient(client.app)
    other.cookies.set(COOKIE, runtime.store.create_owner_session())
    other_status = send(other, "other-watch", "查看我的价格提醒").json()
    assert "没有进行中" in other_status["message"]
    assert client.post(f"{ROOT}/{watch['id']}/stop", json={}, headers=HEADERS).is_success
    with runtime.store.connection() as db:
        assert db.execute("select count(*) from commerce_price_watches").fetchone()[0] == 0
    assert tuple(provider.calls) == original


@pytest.mark.parametrize("words", [
    "刚才托你留意价格的那几件东西，后来有合适的了吗？",
    "有進展嗎，之前幫我盯的價格？",
    "我那个到价提醒有结果了没",
    "Any updates on my price alerts?",
    "Have any of my price watches matched?",
])
def test_clear_status_after_reopening_needs_no_model_or_seller(catalog, words):  # noqa: F811
    client, runtime, provider, model = catalog
    token, _ = search(client)
    watch = setup_watch(client, "catalog", token, 5500)
    with runtime.store.connection(write=True) as db:
        db.execute("UPDATE commerce_price_watches SET state='matched' WHERE id=?", (watch["id"],))
    runtime.shop_catalogue.close()
    result = send(client, "reopen-watch", words).json()
    assert result["kind"] == "price_watches" and "曾达到" in result["message"], result
    assert "watch_draft" not in result and not model.requests
    assert len(provider.calls) == 1


@pytest.mark.parametrize("text", [
    "帮我留意价格，低于一百港币就通知我",
    "我那个到价提醒现在可以帮我取消吗",
    "昨天买的那件东西，现在发货了吗？",
    "Can you change my price alerts?",
    "What's the price of a new charger?",
])
def test_progress_read_does_not_consume_new_conditions_or_another_topic(text):
    from desk.price_watches import asks_status
    assert not asks_status(text)


def test_voice_price_review_and_later_status_are_distinct(catalog):  # noqa: F811
    import asyncio
    from test_voice_offer_continuity import spoken

    client, runtime, provider, _ = catalog
    token, params = search(client)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    result = asyncio.run(
        spoken(
            runtime,
            owner,
            params["conversation_id"],
            "这两件加起来低于四十港元才通知我，先别买。",
            [("review_current_offer", {"category": "product", "action": "price_alert"})],
            expect_review=True,
        )
    )
    assert result["watch_draft"] == {"kind": "catalog", "ceiling_minor": 3999, "source_id": token}
    assert not client.get(ROOT).json()["watches"]
    watch = setup_watch(client, "catalog", token, 3999)
    progress = asyncio.run(
        spoken(runtime, owner, None, "之前盯的东西呢？", [("price_alert_status", {})])
    )
    assert progress["type"] == "price_alert_status" and "1 项" in progress["message"]
    assert token not in json.dumps(progress) and "watch_draft" not in progress
    assert [item["id"] for item in client.get(ROOT).json()["watches"]] == [watch["id"]]
    assert len(provider.calls) == 1


def test_match_rechecks_stock_subtotal_and_new_price_without_catalogue_persistence(
    catalog, monkeypatch  # noqa: F811
):
    c, rt, provider, _ = catalog
    token, params = search(c, test_checkout=True)
    watch = setup_watch(c, "catalog", token, 4500)
    assert setup_watch(c, "catalog", token, 4500)["id"] == watch["id"]
    assert not nudge_count(rt, watch)
    assert watch["armed"] and watch["last_minor"] is None
    # The original offers no longer exist. A worker reconstructed over the DB
    # must use only the approved search criteria and fresh supplier evidence.
    rt.shop_catalogue.close()
    worker = PriceWatches(rt)
    now = [rt.store.clock()]
    monkeypatch.setattr(rt.store, "clock", lambda: now[0])
    settings = [True, False]
    monkeypatch.setattr(worker, "_allowed", lambda db: tuple(settings))
    now[0] += timedelta(minutes=6)
    provider.amount = 2300
    worker.advance()
    assert not nudge_count(rt, watch)
    provider.amount = 2100
    provider.stock = False
    now[0] += timedelta(minutes=6)
    worker.advance()
    assert not nudge_count(rt, watch)
    provider.stock = True
    settings[1] = True
    now[0] += timedelta(minutes=6)
    worker.advance()
    assert not nudge_count(rt, watch)
    settings[1] = False
    provider.amount = 2750
    now[0] += timedelta(minutes=6)
    worker.advance()
    assert not nudge_count(rt, watch)
    provider.amount = 2099
    now[0] += timedelta(minutes=6)
    worker.advance()
    worker.advance()
    assert nudge_count(rt, watch) == 1
    assert provider.calls[-1][0] == "get_product"
    saved = c.get(ROOT).json()["watches"][0]
    assert saved["state"] == "matched" and saved["last_minor"] is None
    with rt.store.connection() as db:
        row = dict(
            db.execute("select * from commerce_price_watches where id=?", (watch["id"],)).fetchone()
        )
        blob = json.dumps(row)
        for private in (
            "checkout_url",
            provider.seller,
            provider.variant_id,
            "Fixture Stationery",
            "Current paper notebook",
        ):
            assert private not in blob
    provider.amount = 3100
    too_high = approval(c, watch["id"], params["conversation_id"], key="new-high").json()
    assert "catalog_handle" not in too_high and "目标" in too_high["message"]
    provider.amount = 2050
    reopened = approval(c, watch["id"], params["conversation_id"], key="new-low").json()
    assert reopened["kind"] == "real_shop_catalog"
    handle = reopened["catalog_handle"]
    assert handle["token"] != token and handle["query"]["test_checkout"] is True
    assert handle["query"]["quantity"] == 2 and handle["query"]["max_total_minor"] == 4500
    assert "delivery" not in handle and not c.get("/api/assistant/purchases").json()["purchases"]


def test_invalid_or_foreign_catalogue_cannot_arm_a_background_query(catalog):  # noqa: F811
    c, rt, provider, _ = catalog
    token, _ = search(c)
    body = {"kind": "catalog", "source_id": token, "ceiling_minor": 5000}
    foreign = TestClient(c.app)
    foreign.cookies.set(COOKIE, rt.store.create_owner_session())
    assert not foreign.get(ROOT).json()["sources"]
    assert foreign.post(ROOT, json=body, headers=HEADERS).status_code == 409
    rt.shop_catalogue.close()
    assert c.post(ROOT, json=body, headers=HEADERS).status_code == 409
    assert not c.get(ROOT).json()["watches"] and len(provider.calls) == 1


@pytest.mark.parametrize("change", ["stopped", "signed-out", "mismatch", "different-market"])
def test_late_or_changed_offer_is_never_a_match(catalog, monkeypatch, change):  # noqa: F811
    c, rt, provider, _ = catalog
    token, _ = search(c)
    watch = setup_watch(c, "catalog", token, 6000)
    monkeypatch.setattr(rt.price_watches, "_allowed", lambda db: (True, False))

    def changed():
        if change == "stopped":
            assert c.post(f"{ROOT}/{watch['id']}/stop", json={}, headers=HEADERS).is_success
        elif change == "signed-out":
            with rt.store.connection(write=True) as db:
                db.execute("delete from sessions")

    provider.on_detail = changed
    if change == "different-market":
        provider.currency = "JPY"
    if change == "mismatch":
        original_get = rt.shop_catalogue.api.inspect

        def no_longer_available(*args):
            result = original_get(*args)
            result["offer"]["available"] = False
            return result

        monkeypatch.setattr(rt.shop_catalogue.api, "inspect", no_longer_available)
    with rt.store.connection(write=True) as db:
        db.execute("update commerce_price_watches set next_check=0")
    rt.price_watches.advance()
    assert not nudge_count(rt, watch)
    if change == "stopped":
        assert not c.get(ROOT).json()["watches"]
    if change == "signed-out":
        assert c.get(ROOT).status_code in (401, 403)
    assert all(name in {"search_catalog", "get_product"} for name, _ in provider.calls)
