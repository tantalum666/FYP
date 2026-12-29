from copy import deepcopy
import json

from fastapi.testclient import TestClient

from desk.app import COOKIE
from desk.purchase_history import listing
from desk.store import encode
import test_classroom_flight as flight_suite
import test_shop_basket as basket_suite
from test_conversation_shop_checkout import send


shop_desk = basket_suite.desk
air_desk = flight_suite.agency
PATH = "/api/assistant/purchases"


def completed_shop(shop_desk):
    client, runtime, woo, model = shop_desk
    chat, original = basket_suite.start(client)
    assert client.get(PATH).json()["purchases"] == []
    purchase = send(client, "pay-once", "确认支付 HK$33.00", chat, original).json()[
        "shopping_order"
    ]
    assert purchase["state"] == "completed"
    return client, runtime, woo, model, chat, purchase


def test_opt_in_transcript_reopens_the_basket_at_its_reply_without_an_old_payment_prompt(shop_desk):
    from test_home_continuity import preferences

    client = shop_desk[0]
    client.headers["X-Desk-Request"] = "1"
    preferences(client).raise_for_status()
    _, runtime, woo, _, chat, row = completed_shop(shop_desk)
    writes = list(woo.posts)
    history = client.get("/api/assistant/continuity").json()["turns"]
    assert len(history) == 4 and "确认后我才付款" not in json.dumps(history, ensure_ascii=False)
    assert history[-2]["body"] == "确认支付 HK$33.00"
    assert all(history[pos]["orderKey"] == "shop/" + row["id"] for pos in (1, 3))
    assert all(history[pos]["commerceChat"] == chat for pos in (1, 3))
    assert not runtime.home_history.provider_turns({"kind":"owner", "session": client.cookies[COOKIE]}, "text")
    reviews = client.get("/api/assistant/commerce-reviews", params={"conversation_id":chat}).json()["rows"]
    assert reviews[0]["state"] == "completed" and reviews[0]["receipt"]["charged_minor"] == 3300
    other = TestClient(client.app)
    other.cookies.set(COOKIE, runtime.store.create_owner_session())
    saved = other.get("/api/assistant/continuity").json()["turns"]
    assert not any("orderKey" in turn or "commerceChat" in turn for turn in saved)
    assert woo.posts == writes


def test_voice_order_marker_survives_late_captions_only_for_the_original_login(shop_desk):
    from desk.home_history import SpokenHomeTurns
    from test_home_continuity import preferences

    client, runtime, woo, _, chat_id, order = completed_shop(shop_desk)
    client.headers["X-Desk-Request"] = "1"
    preferences(client, voice=True).raise_for_status()
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.entries[chat_id]
    before = list(woo.posts)
    history = SpokenHomeTurns(runtime.home_history, owner, chat, "voice-session", "zh")
    history.delivered({"type": "transcript", "caption_group": 1, "role": "user", "text": "查一下这笔购物单"})
    history.delivered({"type": "transcript", "caption_group": 1, "role": "assistant", "text": "已核对"})
    history.delivered({"type": "turn_complete", "caption_group": 1})
    history.delivered({"type": "shopping_checkout", "caption_group": 1, "shopping_order": order})
    history.delivered({"type": "transcript", "caption_group": 1, "role": "assistant", "text": "测试购物。"})
    history.delivered({"type": "turn_complete", "caption_group": 1})
    visible = client.get("/api/assistant/continuity").json()["turns"]
    assert len(visible) == 2 and visible[-1]["body"] == "已核对测试购物。"
    assert visible[-1]["orderKey"] == "shop/" + order["id"] and visible[-1]["commerceChat"] == chat_id
    assert woo.posts == before


def test_new_tab_finds_original_receipt_and_other_login_cannot_read_it(shop_desk):
    client, runtime, woo, _, _, row = completed_shop(shop_desk)
    other_tab = TestClient(client.app)
    other_tab.cookies.set(COOKIE, client.cookies[COOKIE])
    listed = other_tab.get(PATH)
    assert listed.headers["cache-control"] == "no-store"
    (item,) = listed.json()["purchases"]
    assert (
        item["id"] == row["id"]
        and item["charged_minor"] == 3300
        and item["status"] == "paid"
        and item["at"]
    )
    assert not {"chat", "merchant_enrolment", "order", "ticket_numbers", "pnr"} & item.keys()
    url = PATH + "/shop/" + item["id"]
    snapshot = other_tab.get(url).json()
    assert (
        snapshot["verified_at"] is None
        and len(snapshot["items"]) == 2
        and snapshot["shipping_minor"] == 800
    )
    before = list(woo.posts)
    checked = other_tab.get(url, params={"verify": "true"}).json()
    assert (
        checked["verified_at"]
        and checked["merchant_order"] == row["receipt"]["order"]
        and checked["charged_minor"] == 3300
    )
    assert woo.posts == before
    stranger = TestClient(client.app)
    stranger.cookies.set(COOKIE, runtime.store.create_owner_session())
    assert stranger.get(PATH).json()["purchases"] == []
    assert stranger.get(url).status_code == 404
    assert stranger.get(url, params={"verify": "true"}).status_code == 404


def test_merchant_recheck_revalidates_scope_after_the_read(shop_desk, monkeypatch):
    client, runtime, woo, _, chat, row = completed_shop(shop_desk)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    original = woo.receipt

    def forget_after_receipt(*args):
        result = original(*args)
        runtime.shop_orders.forget_chat(owner, chat)
        return result

    monkeypatch.setattr(woo, "receipt", forget_after_receipt)
    response = client.get(PATH + "/shop/" + row["id"], params={"verify": "true"})
    assert response.status_code == 404 and "Pocket tissues" not in response.text
    assert client.get(PATH).json()["purchases"] == [] and len(woo.orders) == 1


def test_cursor_is_stable_across_equal_times_and_new_purchases(shop_desk):
    client, runtime, _, _, chat, row = completed_shop(shop_desk)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    owner_id = runtime.shop_orders.owner(owner)
    with runtime.store.connection(write=True) as db:
        raw = json.loads(
            db.execute("SELECT data FROM sandbox_shop_orders WHERE id=?", (row["id"],)).fetchone()[
                0
            ]
        )
        moment = raw["submitted_at"]
        for n in range(1, 5):
            copy = deepcopy(raw)
            copy.update(id=f"{n:032x}", submitted_at=moment)
            db.execute(
                "INSERT INTO sandbox_shop_orders(id,owner,chat,data) VALUES(?,?,?,?)",
                (copy["id"], owner_id, chat, encode(copy)),
            )
    first = listing(runtime, owner, kind="shop", limit=2)
    with runtime.store.connection(write=True) as db:
        newer = deepcopy(raw)
        newer.update(id="e" * 32, submitted_at=moment + 20)
        db.execute(
            "INSERT INTO sandbox_shop_orders(id,owner,chat,data) VALUES(?,?,?,?)",
            (newer["id"], owner_id, chat, encode(newer)),
        )
    middle = listing(runtime, owner, kind="shop", limit=2, cursor=first["next"])
    end = listing(runtime, owner, kind="shop", limit=2, cursor=middle["next"])
    ids = [order["id"] for page in [first, middle, end] for order in page["purchases"]]
    assert len(ids) == len(set(ids)) == 5 and newer["id"] not in ids and end["next"] is None
    assert client.get(PATH, params={"cursor": "wrong"}).status_code == 422


def test_history_does_not_book_capture_or_complete_an_unissued_ticket(air_desk):
    client, path, approval, airline, merchant, _ = air_desk
    assert not client.get(PATH).json()["purchases"]
    airline.issued = False
    proc = client.post(path + "/agency-test-purchase", json=approval).json()
    assert proc["state"] == "processing"
    (submitted,) = client.get(PATH, params={"kind": "flights"}).json()["purchases"]
    assert submitted["approved_minor"] == 120000 and submitted["can_verify"]
    original = PATH + "/air/" + proc["id"]
    writes = (list(airline.orders), list(merchant.writes))
    held = client.get(original, params={"verify": "true"}).json()
    assert (
        held["status"] == "held" and held["held_minor"] == 120000 and held["charged_minor"] is None
    )
    assert (airline.orders, merchant.writes) == writes and not held["ticket_numbers"]
    airline.issued = True
    read = client.get(original, params={"verify": "true"}).json()
    assert (
        read["status"] == "ticketed_held" and read["tickets"] == 1 and read["charged_minor"] is None
    )
    assert (airline.orders, merchant.writes) == writes
    done = flight_suite.status(client, path, approval)
    assert done["state"] == "completed"
    writes = (list(airline.orders), list(merchant.writes))
    paid = client.get(original, params={"verify": "true"}).json()
    assert (
        paid["status"] == "ticketed" and paid["charged_minor"] == 120000 and paid["pnr"] == "ABC123"
    )
    assert (
        paid["ticket_numbers"] == ["9990000000001"] and (airline.orders, merchant.writes) == writes
    )
    assert "card_session" not in json.dumps(paid)
    named = send(client, "history-shortcut", "我之前买过哪些机票？").json()
    assert (named["kind"], named["purchase_filter"]) == ("purchase_history", "flights")
    assert "9990000000001" not in json.dumps(named)


def test_repeat_uses_current_prices_new_order_and_new_authority(shop_desk):
    client, runtime, woo, model, chat, original = completed_shop(shop_desk)
    endpoint = "/api/assistant/messages"

    def ask(key, body):
        return client.post(
            endpoint, headers={"X-Desk-Request": "1", "X-Operation-Id": key}, json=body
        )

    number_of_calls = len(model.requests)
    woo.units[21] = 500
    chosen = {
        "repeat_shop": original["id"],
        "message": "重新核对这张购物单的现价",
        "language": "zh",
    }
    new = ask("repeat-prices", chosen).json()["shopping_order"]
    assert new["id"] != original["id"] and new["state"] == "quoted"
    assert new["previous_purchase_minor"] == 3300 and new["review_minor"] == 3500
    assert not new["receipt"] and not new["approved_minor"] and len(woo.orders) == 1
    assert ask("repeat-prices", chosen).json()["shopping_order"]["id"] == new["id"]
    assert client.get(PATH + "/shop/" + original["id"]).json()["charged_minor"] == 3300
    recent = ask("repeat-by-name", {"message": "按上次的购物清单再买一份", "language": "zh"}).json()
    assert (
        recent["shopping_order"]["review_minor"] == 3500 and len(model.requests) == number_of_calls
    )
    assert len(woo.posts) == 1
    assert (
        ask("incompatible-repeat", {**chosen, "classroom_query": "browse_shop"}).status_code == 409
    )
    stranger = TestClient(client.app)
    stranger.cookies.set(COOKIE, runtime.store.create_owner_session())
    assert (
        stranger.post(
            endpoint,
            headers={"X-Desk-Request": "1", "X-Operation-Id": "repeat-elsewhere"},
            json=chosen,
        ).status_code
        == 404
    )


def test_repeat_keeps_original_budget_and_does_not_copy_prior_payment(shop_desk):
    from woo_basket_fixture import REQUEST

    client, runtime, woo, model = shop_desk
    model.next_calls = [
        ("sandbox_shop_quote", {**REQUEST, "currency": "HKD", "budget_minor": 3300})
    ]
    chat, quote = basket_suite.start(client)
    paid = send(client, "paid-capped", "确认支付 HK$33.00", chat, quote).json()["shopping_order"]
    assert paid["state"] == "completed"
    woo.shipping = 1100

    def post(key, data):
        return client.post(
            "/api/assistant/messages",
            headers={"X-Desk-Request": "1", "X-Operation-Id": key},
            json=data,
        )

    result = post(
        "repeat-expensive", {"message": "按原清单核价", "repeat_shop": paid["id"], "language": "zh"}
    ).json()
    held = result["shopping_order"]
    assert (
        held["id"] != paid["id"]
        and held["state"] == "edit_unavailable"
        and not held["review_minor"]
    )
    assert held["budget_minor"] == 3300 and held["unavailable_reason"] == "SHOP_OVER_BUDGET"
    updated = post(
        "raise-repeat-cap",
        {
            "message": "预算调整到 HK$40.00",
            "language": "zh",
            "conversation_id": result["conversation_id"],
            "basket_edit_target": {
                "id": held["id"],
                "version": held["version"],
                "amount_minor": None,
            },
            "basket_change": {"currency": "HKD", "budget_minor": 4000},
        },
    ).json()["shopping_order"]
    assert (
        updated["state"] == "quoted"
        and updated["review_minor"] == 3600
        and updated["id"] == held["id"]
    )
    assert not updated["receipt"] and len(woo.posts) == 1


def test_forget_while_repricing_never_materializes_a_draft_from_the_forgotten_order(
    shop_desk, monkeypatch
):
    client, runtime, woo, _, chat, row = completed_shop(shop_desk)
    quote = woo.quote

    def forgot(query):
        current = quote(query)
        runtime.shop_orders.forget_chat({"kind": "owner", "session": client.cookies[COOKIE]}, chat)
        return current

    monkeypatch.setattr(woo, "quote", forgot)
    response = client.post(
        "/api/assistant/messages",
        headers={"X-Desk-Request": "1", "X-Operation-Id": "forgotten-basket"},
        json={"message": "重新核价", "repeat_shop": row["id"]},
    )
    assert (
        response.status_code == 409
        and response.json()["error"]["code"] == "PURCHASE_RECORD_CHANGED"
    )
    with runtime.store.connection() as db:
        assert db.execute("SELECT count(*) FROM sandbox_shop_orders").fetchone()[0] == 1
    assert len(woo.posts) == 1
