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
