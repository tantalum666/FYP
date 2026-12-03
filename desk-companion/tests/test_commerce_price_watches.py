"""A watch reads its original basket or whole-party trip and never buys by itself."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Event
import json

from fastapi.testclient import TestClient
import pytest

from desk.app import COOKIE
from desk.price_watches import PriceWatches
from test_classroom_flight import agency  # noqa: F401
from test_conversation_shop_checkout import send
from test_shop_basket import desk  # noqa: F401


ROOT = "/api/assistant/price-watches"


@pytest.mark.parametrize(
    "words,expected",
    [
        ("降到三十三港元的时候提醒我，刚才那篮商品。", {"ceiling_minor": 3300, "kind": "shop"}),
        ("提醒我，这趟机票整单到 HK$12,000 以下。", {"ceiling_minor": 1200000, "kind": "air"}),
        ("整篮少于 33 港元就通知我。", {"ceiling_minor": 3299, "kind": "shop"}),
        (
            "Let me know when the whole basket is at or below HKD 33.",
            {"ceiling_minor": 3300, "kind": "shop"},
        ),
        ("机票低于100美元时提醒我", {"requires_amount": True}),
        ("别在总价降到33港元的时候通知我", None),
        ("提醒我明天出门，顺便看看机票", None),
    ],
)
def test_reordered_alert_requests_prefill_a_review_in_the_buyer_currency(words, expected):
    from desk.price_watches import requested_target

    assert requested_target(words) == expected


@pytest.fixture
def basket(desk, monkeypatch):  # noqa: F811
    c, rt, woo, model = desk
    monkeypatch.setattr(woo, "enrolment", lambda: "original-demo-shop")
    monkeypatch.setattr(
        woo,
        "pinned",
        lambda mark: woo if mark == "original-demo-shop" else pytest.fail("wrong merchant"),
    )
    rt.shop_orders.classroom_provider = woo
    original = send(c, "watch-original", "Prepare the test basket").json()
    order = original["shopping_order"]
    now = [rt.store.clock()]
    rt.store.clock = lambda: now[0]
    with rt.store.connection(write=True) as db:
        db.execute(
            "UPDATE workspace_preferences SET data=json_set(data,'$.quiet_enabled',json('false'),'$.proactivity','normal')"
        )
    return c, rt, woo, model, original["conversation_id"], order, now


def setup_watch(c, kind, source, target, cadence=5):
    response = c.post(
        ROOT,
        json={
            "kind": kind,
            "source_id": source,
            "ceiling_minor": target,
            "interval_minutes": cadence,
            "hours": 1,
        },
        headers={"X-Desk-Request": "1"},
    )
    assert response.is_success, response.text
    return response.json()


def nudge_count(rt, watch):
    with rt.store.connection() as db:
        return db.execute(
            "SELECT count(*) FROM notice_inbox WHERE id=?", ("price-watch-" + watch["id"],)
        ).fetchone()[0]


def approval(c, ref, chat, key="prepare-matched"):
    return c.post(
        "/api/assistant/messages",
        headers={"X-Desk-Request": "1", "X-Operation-Id": key},
        json={
            "conversation_id": chat,
            "message": "按价格提醒重新核价",
            "price_watch_review": ref,
            "language": "zh",
        },
    )


def test_closed_page_worker_checks_delivered_total_once_and_fresh_payment_remains_unapproved(
    basket,
):
    c, rt, woo, model, chat, order, now = basket
    a = setup_watch(c, "shop", order["id"], 3250)
    assert a["last_minor"] == 3300 and nudge_count(rt, a) == 0 and not woo.posts
    assert setup_watch(c, "shop", order["id"], 3250)["id"] == a["id"]
    other = TestClient(c.app)
    other.cookies.set(COOKIE, rt.store.create_owner_session())
    assert other.get(ROOT).json() == {"watches": [], "sources": []}
    assert (
        other.post(
            ROOT + "/" + a["id"] + "/stop", headers={"X-Desk-Request": "1"}, json={}
        ).status_code
        == 404
    )
    woo.units[21] = 350
    rt.price_watches.advance()
    assert nudge_count(rt, a) == 0
    now[0] += timedelta(minutes=6)
    rt.price_watches = PriceWatches(rt)
    rt.price_watches.advance()
    latest = c.get(ROOT).json()["watches"][0]
    assert latest["state"] == "matched" and latest["last_minor"] == 3200
    now[0] += timedelta(minutes=10)
    rt.price_watches.advance()
    assert nudge_count(rt, a) == 1 and not woo.posts
    woo.shipping = 1500
    high = approval(c, a["id"], chat, "now-too-high")
    assert high.is_success and high.json()["kind"] == "clarify"
    woo.shipping = 800
    fresh = approval(c, a["id"], chat)
    assert fresh.is_success, fresh.text
    cart = fresh.json()["shopping_order"]
    assert (
        cart["id"] != order["id"] and cart["state"] == "quoted" and cart["approved_minor"] is None
    )
    assert cart["review_minor"] == 3200 and cart["budget_minor"] == 3250 and not woo.posts
    # The merchant independently charges two HK$3.50 packs, a HK$17 pen
    # and HK$8 delivery. Its retained checkout fixture starts at HK$33.
    for basis in (woo.cart_basis, woo.gateway_terms):
        basis["items"][0]["subtotal_minor"] = 700
        basis.update(subtotal_minor=2400, total_minor=3200)
    woo.captured = 3200
    paid = send(c, "pay-alert-cart", "确认支付 HK$32.00", chat, cart).json()["shopping_order"]
    assert paid["receipt"]["charged_minor"] == 3200
    assert c.get(ROOT).json()["watches"][0]["state"] == "purchased"
    repeat = approval(c, a["id"], chat, "already-purchased-watch").json()
    assert repeat["kind"] == "purchase_history" and len(woo.posts) == 1


def test_already_in_budget_and_quiet_hours_do_not_send_an_immediate_or_obsolete_alert(basket):
    c, rt, woo, _, _, order, now = basket
    a = setup_watch(c, "shop", order["id"], 3500)
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert nudge_count(rt, a) == 0 and not c.get(ROOT).json()["watches"][0]["armed"]
    woo.shipping = 1300
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert c.get(ROOT).json()["watches"][0]["armed"]
    with rt.store.connection(write=True) as db:
        db.execute(
            "UPDATE workspace_preferences SET data=json_set(data,'$.quiet_enabled',json('true'),'$.quiet_start','00:00','$.quiet_end','00:00')"
        )
    woo.shipping = 800
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert nudge_count(rt, a) == 0
    with rt.store.connection(write=True) as db:
        db.execute(
            "UPDATE workspace_preferences SET data=json_set(data,'$.quiet_enabled',json('false'))"
        )
    woo.shipping = 1300
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert nudge_count(rt, a) == 0
    woo.shipping = 800
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert nudge_count(rt, a) == 1


def test_reviewing_a_different_watch_window_or_bought_original_does_not_silently_rearm(basket):
    c, rt, woo, _, _, order, now = basket
    a = setup_watch(c, "shop", order["id"], 3250)
    change = c.post(
        ROOT,
        headers={"X-Desk-Request": "1"},
        json={
            "kind": "shop",
            "source_id": order["id"],
            "ceiling_minor": 3250,
            "interval_minutes": 5,
            "hours": 2,
        },
    )
    assert change.status_code == 409
    # Another device could have approved the original basket since the watch was armed.
    with rt.store.connection(write=True) as db:
        db.execute(
            "UPDATE sandbox_shop_orders SET data=json_set(data,'$.approved',3300,'$.state','submitting'),serial=serial+1 WHERE id=?",
            (order["id"],),
        )
    woo.units[21] = 350
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    current = c.get(ROOT).json()["watches"][0]
    assert current["state"] == "purchase_started"
    assert nudge_count(rt, a) == 0 and not woo.posts


def test_forgetting_the_original_conversation_retracts_its_delivered_notice_and_price_watch(basket):
    c, rt, woo, _, chat, order, now = basket
    watch = setup_watch(c, "shop", order["id"], 3250)
    woo.units[21] = 350
    now[0] += timedelta(minutes=6)
    rt.price_watches.advance()
    assert nudge_count(rt, watch) == 1
    forgotten = c.delete("/api/voice/conversations/" + chat, headers={"X-Desk-Request": "1"})
    assert forgotten.is_success, forgotten.text
    with rt.store.connection() as db:
        assert not db.execute(
            "SELECT 1 FROM commerce_price_watches WHERE id=?", (watch["id"],)
        ).fetchone()
        notice = db.execute(
            "SELECT state FROM notice_inbox WHERE id=?", ("price-watch-" + watch["id"],)
        ).fetchone()
        assert not notice or notice[0] == "dismissed"
    assert not c.get(ROOT).json()["watches"]


def test_queued_manual_check_and_scheduler_share_one_supplier_poll(basket):
    c, rt, woo, _, _, order, _ = basket
    watch = setup_watch(c, "shop", order["id"], 3000)
    from desk.conversation import Conversations

    principal = {"kind": "owner", "session": c.cookies.get(COOKIE)}
    assert Conversations.owner(principal)
    rt.price_watches.queue_check(principal, None, watch["id"])
    reads = len(woo.addressed)
    rt.price_watches.advance()
    after = len(woo.addressed)
    assert after > reads
    rt.price_watches.advance(principal, None, watch["id"], True)
    assert len(woo.addressed) == after and not woo.posts


def test_stopping_while_merchant_is_replying_cannot_deliver_and_an_expired_login_cannot_continue(
    basket, monkeypatch
):
    c, rt, woo, _, _, order, now = basket
    a = setup_watch(c, "shop", order["id"], 3250)
    woo.units[21] = 350
    start, finish = Event(), Event()
    before = woo.requote

    def slow(option):
        start.set()
        assert finish.wait(4)
        return before(option)

    monkeypatch.setattr(woo, "requote", slow)
    now[0] += timedelta(minutes=6)
    with ThreadPoolExecutor(max_workers=1) as pool:
        work = pool.submit(rt.price_watches.advance)
        try:
            assert start.wait(2)
            other = PriceWatches(rt)
            other.advance()
            assert c.post(
                ROOT + "/" + a["id"] + "/stop", headers={"X-Desk-Request": "1"}, json={}
            ).is_success
        finally:
            finish.set()
        work.result(timeout=4)
    assert nudge_count(rt, a) == 0 and not c.get(ROOT).json()["watches"]
    b = setup_watch(c, "shop", order["id"], 3250)
    now[0] += timedelta(days=1)
    rt.price_watches.advance()
    assert nudge_count(rt, b) == 0 and not woo.posts


def test_air_alert_uses_repriced_matching_seats_and_baggage_and_stops_when_source_is_bought(agency):  # noqa: F811
    c, path, buy, air, merchant, _ = agency
    rt = c.app.state.runtime
    with rt.store.connection(write=True) as db:
        db.execute(
            "UPDATE workspace_preferences SET data=json_set(data,'$.quiet_enabled',json('false'))"
        )
    ref = path.rsplit("/", 1)[1]
    w = setup_watch(c, "air", ref, 119000)
    assert w["last_minor"] == 120000
    air.price = 1100
    air.kg = 5

    def call():
        return c.post(ROOT + "/" + w["id"] + "/check", headers={"X-Desk-Request": "1"}, json={})

    bad = call()
    assert bad.is_success and bad.json()["last_minor"] is None and nudge_count(rt, w) == 0
    air.kg = 23
    found = call()
    assert found.is_success, found.text
    assert (
        found.json()["last_minor"] == 110000
        and found.json()["state"] == "matched"
        and not merchant.writes
        and not air.orders
    )
    review = approval(c, w["id"], buy["conversation_id"])
    assert review.is_success, review.text
    result = review.json()["live_flight_checkout"]
    assert (
        result["market"]["max_hkd"] == 1190
        and not result["receipt"]
        and result["provider"] == "nuitee_sandbox"
    )
    assert not merchant.writes and not air.orders


def test_one_unavailable_airport_still_allows_a_fresh_matching_fare(agency, monkeypatch):  # noqa: F811
    from desk.price_watch_sources import flight_amount
    from desk.store import DomainError

    c, path, _, air, merchant, _ = agency
    rt = c.app.state.runtime
    with rt.store.connection() as db:
        original = json.loads(
            db.execute(
                "SELECT data FROM live_flight_checkouts WHERE id=?", (path.rsplit("/", 1)[1],)
            ).fetchone()[0]
        )
    original["market"]["destination"] = ["PKX", "PEK"]
    supplier = rt.live_flight_checkouts.nuitee
    search = supplier.search
    visited = []

    def one_airport(query, *, principal, search_id=None):
        visited.append(query.destination)
        if query.destination == "PKX":
            raise DomainError("FLIGHT_NUITEE_REQUEST_FAILED", 502)
        return search(query, principal=principal, search_id=search_id)

    monkeypatch.setattr(supplier, "search", one_airport)
    value, reason = flight_amount(rt, original, lambda: None, 130000)
    assert (
        visited == ["PKX", "PEK"] and value == 120000 and reason == "PRICE_WATCH_PARTIAL_AIRPORTS"
    )
    assert not merchant.writes and not air.orders
