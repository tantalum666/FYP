"""Real text entry and supplier adapter with isolated Session and supplier transports."""

from datetime import datetime, timezone
import json

import httpx
from fastapi.testclient import TestClient
import pytest

from desk.app import create_app
from desk.flight_booking.market_search import MarketFlightRequest, accepted_airports
from session_protocol_fixture import install_session_protocol

DAY = "2030-04-19"
QUESTION = "东京想飞成田机场（NRT）还是羽田机场（HND）？"
REQUEST = {
    "origin": "TPE",
    "destination": "Tokyo (NRT or HND)",
    "departure": DAY,
    "adults": 1,
    "checked_bag_kg": 18,
}


class MarketLane:
    def __init__(self, runtime):
        self.searches = []
        self.gets = []
        self.pending = set()
        self.enriching = set()
        self.timed_out = set()
        self.fail = set()
        self.price = {"NRT": 1010, "HND": 820}
        self.grant = "sample-grant"
        self.bag_proven = False
        runtime.letsfg_auth.account = lambda: {"connected": bool(self.grant), "version": self.grant}
        runtime.letsfg_auth.grant = lambda principal: ("synthetic", self.grant)
        runtime.live_flight_provider.transport = httpx.MockTransport(self.handle)

    def handle(self, req):
        path = req.url.path
        if path == "/api/search":
            body = json.loads(req.content)
            self.searches.append(body)
            return httpx.Response(202, json={"search_id": "ws_" + body["destination"]})
        assert req.method == "GET" and path.startswith("/api/results/"), (req.method, path)
        airport = path.rsplit("_", 1)[1]
        self.gets.append(airport)
        if airport in self.timed_out:
            self.timed_out.remove(airport)
            raise httpx.ReadTimeout("read paused", request=req)
        if airport in self.fail:
            return httpx.Response(503, json={})
        if airport in self.pending:
            self.pending.remove(airport)
            return httpx.Response(200, json={"status": "searching"})
        dates = next(row for row in self.searches if row["destination"] == airport)
        origin = dates["origin"]
        day = dates["date_from"]
        offer = {
            "id": "wo_" + airport,
            "currency": "HKD",
            "price": self.price[airport],
            "stops": 0,
            "origin": origin,
            "destination": airport,
            "departure_time": day + "T12:00:00",
            "arrival_time": day + "T15:15:00",
            "airline_code": "CI",
            "flight_number": "CI100",
        }
        if self.bag_proven:
            offer.update(
                conditions_source="airline",
                conditions={
                    "baggage": "1 checked bag of 20 kg per passenger included on all flights"
                },
            )
        return httpx.Response(200, json={
            "status": "completed", "offers": [offer], "gf_enrich_pending": airport in self.enriching,
        })


def send(client, words, key, chat=None):
    res = client.post(
        "/api/assistant/messages",
        json={"message": words, "language": "zh", "conversation_id": chat},
        headers={"X-Desk-Request": "1", "X-Operation-Id": key},
    )
    res.raise_for_status()
    return res.json()


@pytest.fixture
def desk(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_TRAVEL_SUPPLIER", "letsfg")
    monkeypatch.setenv("DESK_LETSFG_SANDBOX_ENABLED", "1")
    app = create_app(
        tmp_path,
        password="fixture",
        scheduler=False,
        clock=lambda: datetime(2030, 4, 18, 3, 0, tzinfo=timezone.utc),
    )
    c = TestClient(app, headers={"X-Desk-Request": "1"})
    c.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    r = app.state.runtime
    return c, r, install_session_protocol(r), MarketLane(r)


def test_either_airport_keeps_party_date_and_bag_through_verified_prices(desk):
    c, r, model, lane = desk
    model.final = QUESTION
    one = send(c, "明天从台北去东京，一位成人，要托运一件18公斤的行李。请查航班。", "first")
    assert "HND" in one["message"] and not lane.searches
    model.next_calls = [("live_flight_search", REQUEST)]
    reply = send(c, "都行", "either", one["conversation_id"])
    assert reply["kind"] == "live_flight_checkout", reply
    view = reply["live_flight_checkout"]
    assert view["state"] == "offers", view
    assert view["opened_at"] == r.store.clock().isoformat(timespec="microseconds").replace("+00:00", "Z")
    assert [q["destination"] for q in lane.searches] == ["NRT", "HND"]
    assert all(
        q["origin"] == "TPE" and q["adults"] == 1 and q["date_from"] == DAY for q in lane.searches
    )
    assert view["market"]["checked_bag_kg"] == 18
    assert [(o["outbound"][-1]["destination"], o["fare_minor"]) for o in view["choices"]] == [
        ("HND", 82000),
        ("NRT", 101000),
    ]
    assert all(o["total_minor"] is None and not o["payable"] for o in view["choices"])
    assert (
        send(c, "都行", "either", one["conversation_id"])["live_flight_checkout"]["id"]
        == view["id"]
    )
    assert len(lane.searches) == 2
    link = f"/api/assistant/flight-checkouts/{view['id']}"
    chosen = c.post(
        link + "/actions",
        json={
            "conversation_id": one["conversation_id"],
            "version": view["version"],
            "action": "select",
            "number": 2,
        },
    ).json()
    assert (
        chosen["selected"] == 2
        and chosen["state"] == "seller_only"
        and chosen["source"]["request"]["destination"] == "NRT"
    )
    assert lane.gets[-1] == "NRT"
    with r.store.connection() as db:
        assert db.execute("select count(*) from sandbox_flight_bookings").fetchone()[0] == 0
        assert (
            db.execute(
                "select count(*) from operations where id like 'letsfg-live-order/%'"
            ).fetchone()[0]
            == 0
        )


def test_one_route_fails_other_completes_without_restarting_search(desk):
    c, r, model, lane = desk
    lane.pending.add("NRT")
    lane.fail.add("HND")
    model.next_calls = [("live_flight_search", REQUEST)]
    reply = send(c, "查台北去东京两座机场的价格", "search")
    first = reply["live_flight_checkout"]
    assert first["state"] == "searching"
    url = f"/api/assistant/flight-checkouts/{first['id']}/actions"
    view = c.post(
        url,
        json={
            "action": "status",
            "version": first["version"],
            "conversation_id": reply["conversation_id"],
        },
    ).json()
    assert view["state"] == "offers" and len(view["choices"]) == 1
    assert [r["state"] for r in view["routes"]] == ["offers", "unavailable"]
    assert len(lane.searches) == 2
    lane.grant = "different"
    hidden = c.get(
        url.removesuffix("/actions"), params={"conversation_id": reply["conversation_id"]}
    ).json()
    assert hidden["state"] == "source" and hidden["choices"] == []


def test_an_explicit_airport_choice_is_not_broadened():
    from types import SimpleNamespace

    chat = SimpleNamespace(
        items=[{"role": "assistant", "text": "希思罗（LHR）还是盖特威克（LGW）？"}]
    )
    q = MarketFlightRequest.model_validate(REQUEST | {"destination": "LHR"}).model_dump()
    assert accepted_airports(q, "都行", chat)["destination"] == ["LHR", "LGW"]
    assert accepted_airports(q, "只要希思罗", chat)["destination"] == ["LHR"]


def test_parallel_airport_calls_make_one_scoped_list_and_spoken_choice_only_reprices(desk):
    c, r, model, lane = desk
    model.next_calls = [
        ("live_flight_search", REQUEST | {"destination": d}) for d in ("NRT", "HND")
    ]
    reply = send(c, "帮我查成田和羽田机场", "both-functions")
    view = reply["live_flight_checkout"]
    assert view["market"]["destination"] == ["NRT", "HND"]
    assert len(view["choices"]) == 2 and len(lane.searches) == 2
    selected = send(c, "选第二班", "choose", reply["conversation_id"])
    assert selected["live_flight_checkout"]["selected"] == 2
    assert selected["live_flight_checkout"]["state"] == "seller_only"
    assert len(lane.searches) == 2 and lane.gets[-1] == "NRT"


def test_unconnected_desk_keeps_requested_airports_and_makes_no_sandbox_order(desk):
    c, _, model, lane = desk
    lane.grant = None
    model.next_calls = [("live_flight_search", REQUEST)]
    view = send(c, "帮我查台北飞东京", "needs-connection")["live_flight_checkout"]
    assert view["state"] == "source" and not view["connected"] and view["choices"] == []
    assert view["market"]["destination"] == ["NRT", "HND"] and not lane.searches


def test_selected_airport_is_repriced_and_a_changed_total_never_submits(desk):
    c, runtime, model, lane = desk
    lane.bag_proven = True
    model.next_calls = [("live_flight_search", REQUEST)]
    reply = send(c, "查这两个机场", "listed")
    view = reply["live_flight_checkout"]
    chat = reply["conversation_id"]
    pick = next(o for o in view["choices"] if o["outbound"][-1]["destination"] == "HND")
    principal = {"kind": "owner", "id": "owner", "session": c.cookies["desk_companion_session"]}
    checkout = runtime.live_flight_checkouts
    reviewed = checkout.action(
        principal, chat, view["id"], "select", view["version"], pick["number"]
    )
    assert reviewed["state"] == "review" and pick["total_minor"] == 82000
    lane.price["HND"] = 845
    changed = checkout.confirm(
        principal, chat, view["id"], reviewed["version"], 82000, "HKD", [], "fixture@example.test"
    )
    assert changed["state"] == "review" and changed["reason"] == "terms_changed"
    assert changed["choices"][pick["number"] - 1]["total_minor"] == 84500
    with runtime.store.connection() as db:
        assert (
            db.execute(
                "select count(*) from operations where id like 'letsfg-live-order/%'"
            ).fetchone()[0]
            == 0
        )


def test_parallel_searches_cannot_drop_different_bag_or_budget_constraints():
    from desk.flight_booking.market_search import combine
    from desk.store import DomainError

    left = {"origin": ["TPE"], "destination": ["HND"], "departure": DAY}
    right = left | {"destination": ["NRT"]}
    assert combine(left, right | {"adults": 1})["destination"] == ["HND", "NRT"]
    for extra in ({"max_hkd": 500}, {"checked_bag_kg": 18}, {"return_date": "2030-04-22"}):
        with pytest.raises(DomainError, match="FLIGHT_DIFFERENT_SEARCH_TERMS"):
            combine(left, right | extra)
        with pytest.raises(DomainError, match="FLIGHT_DIFFERENT_SEARCH_TERMS"):
            combine(left | extra, right)

def test_airport_reply_in_daily_chat_keeps_the_requested_classroom_supplier(desk, monkeypatch):
    from desk.flight_booking.agency_card import AgencyTestCard
    from test_classroom_flight import Merchant

    client, runtime, model, real_seller = desk
    checkout = runtime.live_flight_checkouts
    checkout.agency_card = AgencyTestCard(Merchant())
    monkeypatch.setattr(checkout.nuitee, "account", lambda: {"connected": True, "version": "classroom"})
    seen = []
    def search(query, *, principal, search_id=None):
        seen.append((query.origin, query.destination, query.checked_bag_kg, query.adults))
        return {"state":"unavailable", "offers":[]}
    monkeypatch.setattr(checkout.nuitee, "search", search)
    model.final = QUESTION
    first = send(client, "用课堂沙盒找明天台北去东京的机票，一个人十八公斤托运。", "start-classroom")
    assert not seen and not real_seller.searches
    model.next_calls = [("live_flight_search", {**REQUEST, "destination": ["NRT"]})]
    result = send(client, "两个机场都可以。", "answer-airports", first["conversation_id"])
    view = result["live_flight_checkout"]
    assert view["provider"] == "nuitee_sandbox" and view["settlement"] == "agency_sandbox"
    assert seen == [("TPE","NRT",18,1), ("TPE","HND",18,1)] and not real_seller.searches

@pytest.mark.parametrize("words, matches", [
    ("最快的，是刚才哪班？", True),
    ("帮我选刚才含行李总价最低的那班", True),
    ("选含托运行李总价最低的那班，帮我核价。", True),
    ("總價最低的那班，請重新核一下價。", True),
    ("Recheck the price of the cheapest flight, please.", True),
    ("Which of those flights was cheapest?", True),
    ("帮我选去伦敦最快的航班", False),
    ("请选总价最低的商务舱", False),
    ("Choose the fastest British Airways flight", False),
    ("不要最便宜的，选最快的", False),
    ("帮我核价，明天改从上海出发，还是选最便宜的。", False),
    ("Reprice the cheapest flight with a 30 kg allowance.", False),
    ("最便宜的先别核价，我想换日子。", False),
])
def test_an_existing_comparison_cannot_swallow_new_trip_constraints(words, matches):
    from desk.flight_booking.preferences import existing_preference
    assert existing_preference(words) is matches


@pytest.mark.parametrize("request_to_select", [
    "帮我选刚才含行李总价最低的那班",
    "选含托运行李总价最低的那班，帮我核价。",
    "总价最低的那班，先帮我核一下价。",
    "含托运行李的总价帮我再核对一下，最低的那班。",
    "Please reprice the cheapest flight including checked baggage.",
])
def test_lowest_total_does_not_select_for_an_information_question_and_checks_price_shifts(desk, request_to_select):
    c,r,model,lane=desk
    lane.bag_proven=True
    model.next_calls=[("live_flight_search",REQUEST)]
    first=send(c,"比较台北飞东京两个机场的票","compare-original")
    card,chat=first["live_flight_checkout"],first["conversation_id"]
    reads=list(lane.gets)
    question=send(c,"刚才哪班航班总价最低？","rank-information",chat)["live_flight_checkout"]
    assert question["state"]=="offers" and question["selected"] is None
    question=send(c,"帮我核对一下，刚才哪班航班总价最低？","verify-comparison-only",chat)["live_flight_checkout"]
    assert question["state"]=="offers" and question["selected"] is None
    advice=question["fare_comparison"]
    assert advice["eligible"]==2 and advice["choices"][0]["amount_minor"]==82000 and lane.gets==reads
    lane.price["HND"]=1500
    selected=send(c,request_to_select,"rank-select",chat)["live_flight_checkout"]
    assert selected["id"] == card["id"]
    assert selected["state"]=="review"
    winner=selected["choices"][selected["selected"]-1]
    assert winner["outbound"][-1]["destination"]=="NRT" and winner["total_minor"]==101000
    assert selected["fare_comparison"]["selected"]==winner["number"]
    assert lane.gets[len(reads):]==["HND","NRT"] and not selected["receipt"] and len(lane.searches)==2


def test_fastest_eligible_airport_fare_survives_more_than_eight_cheaper_candidates(desk):
    c,r,model,lane=desk
    lane.bag_proven=True
    def inventory(req):
        response=lane.handle(req)
        if req.method!="GET" or not req.url.path.endswith("ws_NRT"):
            return response
        data=response.json()
        template=data["offers"][0]
        options=[{**template,"id":f"slow{i}","price":900+i,"arrival_time":DAY+"T20:00:00"}
                 for i in range(14)]
        options.append({**template,"id":"fasteligible","price":1250,"arrival_time":DAY+"T14:30:00"})
        options.append({**template,"id":"overbudget","price":1800,"arrival_time":DAY+"T14:00:00"})
        return httpx.Response(200,json={**data,"offers":options})

    r.live_flight_provider.transport=httpx.MockTransport(inventory)
    model.next_calls=[("live_flight_search",{**REQUEST,"max_hkd":1300})]
    answer=send(c,"查两个机场，预算一千三百港币，行李十八公斤。","many-fares")
    card=answer["live_flight_checkout"]
    assert len(card["choices"])==8 and {o["outbound"][-1]["destination"] for o in card["choices"]}=={"NRT","HND"}
    path="/api/assistant/flight-checkouts/"+card["id"]+"/actions"
    response=c.post(path,json={"conversation_id":answer["conversation_id"],"action":"fare_duration",
                               "version":card["version"],"preference_pick":True})
    assert response.is_success,response.text
    chosen=response.json()
    comparison=chosen["fare_comparison"]
    assert comparison["eligible"]==8 and comparison["supplier_matches"]==16
    fastest=comparison["choices"][0]
    assert fastest["criterion"]=="duration" and fastest["amount_minor"]==125000
    assert fastest["seconds"]==90*60 and chosen["state"]=="review" and chosen["selected"]==fastest["number"]
    assert not chosen["receipt"]


def test_a_second_reprice_that_changes_the_best_offer_releases_the_stale_selection(desk):
    c, _, model, lane = desk
    lane.bag_proven = True
    model.next_calls = [("live_flight_search", REQUEST)]
    first=send(c,"台北到东京成田或羽田的航班","volatile-original")
    card,chat=first["live_flight_checkout"],first["conversation_id"]
    lane.price.update(HND=1400,NRT=1500)
    result=c.post("/api/assistant/flight-checkouts/"+card["id"]+"/actions",
                  json={"conversation_id":chat,"version":card["version"],"action":"fare_price","preference_pick":True})
    result.raise_for_status()
    view = result.json()
    assert view["state"]=="offers" and view["selected"] is None and view["fare_comparison"]["changed"]
    assert not view["receipt"] and len(lane.gets)==4


def test_party_budget_filters_by_supplier_total_even_if_the_base_fare_is_cheaper(desk,monkeypatch):
    c, r, model, lane = desk
    lane.bag_proven = True
    search=r.live_flight_provider.search
    def fees(query,**kwargs):
        res=search(query,**kwargs)
        for offer in res.get("offers",[]):
            offer["fare_minor"]=70000
            offer["total_minor"]=95000 if query.destination=="HND" else 85000
        return res
    monkeypatch.setattr(r.live_flight_provider,"search",fees)
    model.next_calls=[("live_flight_search",{**REQUEST,"max_hkd":900})]
    view=send(c,"两座东京机场都可以，含行李最多九百港元","total-budget")["live_flight_checkout"]
    assert [(o["outbound"][-1]["destination"],o["total_minor"]) for o in view["choices"]]==[("NRT",85000)]


def test_travel_time_includes_connections_and_excludes_the_stay_at_destination():
    from desk.flight_booking.preferences import moments
    def leg(a,b,start,end):return {"origin":a,"destination":b,"departs":start,"arrives":end}
    assert moments({"outbound":[leg("HKG","NRT","2030-04-19T20:00","2030-04-20T01:00")],
                    "inbound":[leg("NRT","KIX","2030-04-25T12:00","2030-04-25T13:00"),
                               leg("KIX","HKG","2030-04-25T15:00","2030-04-25T18:00")]}) == (11*3600,1)


def test_typed_trip_continues_without_model_and_retries_original_search(desk, monkeypatch):
    from desk.openai_sessions import SessionAPI

    c, runtime, _, lane = desk
    def no_model(*args, **kwargs):
        pytest.fail("An explicit flight itinerary should go straight to the supplier")
    monkeypatch.setattr(SessionAPI, "request", no_model)
    intro = send(c, "帮我买机票", "ask-flight")
    chat = intro["conversation_id"]
    assert intro["live_flight_checkout"]["state"] == "no_source"
    words = "香港去羽田，10号出发，单程"
    found = send(c, words, "haneda", chat)["live_flight_checkout"]
    data = found["market"]
    assert (data["origin"], data["destination"], data["departure"], data["return_date"], data["adults"]) == (
        ["HKG"], ["HND"], "2030-05-10", None, 1)
    assert found["state"] == "offers" and found["provider"] == "letsfg"
    assert found["choices"][0]["outbound"][-1]["destination"] == "HND"
    assert send(c, words, "haneda", chat)["live_flight_checkout"]["id"] == found["id"]
    assert len(lane.searches) == 1
    # Without an enrolled card, asking for a test must not start a second live search.
    switch = send(c, "用测试卡", "test-haneda", chat)
    assert switch["error"] == "FLIGHT_TEST_SELLER_UNAVAILABLE"
    assert len(lane.searches) == 1


def test_remembers_only_the_missing_return_date(desk, monkeypatch):
    from desk.openai_sessions import SessionAPI

    c, _, _, lane = desk
    monkeypatch.setattr(SessionAPI, "request", lambda *args, **kwargs: pytest.fail("unexpected model call"))
    chat = send(c, "帮我买机票", "round-intro")["conversation_id"]
    first = send(c, "往返，从香港飞往成田，19号出发，两个人，15公斤行李", "round-start", chat)
    assert first["kind"] == "clarify" and "回来" in first["message"] and not lane.searches
    market = send(c, "23号", "round-return", chat)["live_flight_checkout"]["market"]
    assert market["origin"] == ["HKG"] and market["destination"] == ["NRT"]
    assert (market["departure"], market["return_date"], market["adults"], market["checked_bag_kg"]) == (
        "2030-04-19", "2030-04-23", 2, 15)


@pytest.mark.parametrize("words", [
    "香港去羽田，10号出发，单程，商务舱", "别买香港去羽田的机票，10号出发",
    "香港去羽田，10号出发，单程，转去札幌", "提醒我10号香港去羽田，单程",
    "香港去羽田，2月30日，单程", "东京天气", "香港去羽田，10号，9号，单程",
])
def test_local_route_never_discards_unhandled_terms(words):
    from desk.flight_booking.itinerary_text import interpret
    now = datetime(2026, 12, 6, tzinfo=timezone.utc)
    assert interpret(words, None, now) is None


@pytest.mark.parametrize("words,expected", [
    ("10号出发，单程，香港去羽田", (["HKG"], ["HND"], "2026-12-10")),
    ("请查单程机票，HND 到 HKG，2026-12-10", (["HND"], ["HKG"], "2026-12-10")),
    ("單程，香港飛往東京，明天", (["HKG"], ["HND", "NRT"], "2026-12-07")),
    ("香港去成田，下个月三号，单程", (["HKG"], ["NRT"], "2027-01-03")),
])
def test_local_route_order_and_local_dates(words, expected):
    from desk.flight_booking.itinerary_text import interpret
    market, missing, _ = interpret(words, None, datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert not missing
    assert (market["origin"], market["destination"], market["departure"]) == expected

def test_flexible_airports_must_agree_on_inventory():
    from desk.flight_booking.market_search import combine
    from desk.store import DomainError

    left = {**REQUEST, "destination": "HND", "environment": "sandbox"}
    right = {**left, "destination": "NRT"}
    assert combine(left, right)["environment"] == "sandbox"
    with pytest.raises(DomainError) as mismatch:
        combine(left, {**right, "environment": "production"})
    assert mismatch.value.code == "FLIGHT_DIFFERENT_SEARCH_TERMS"


def test_no_real_order_and_actual_prices_are_separate_instructions():
    from desk.flight_booking.market_search import checkout_seller

    request = dict(environment="sandbox", live_provider="nuitee_production")
    for phrase in ("这次练习一下，不要真实下单", "练一遍，别真实扣款", "Just practice, no real booking."):
        assert checkout_seller(phrase, None, **request) == ("nuitee_sandbox", False)
    for phrase in ("查真实票价，不要真实下单", "Show real fares without a real booking"):
        assert checkout_seller(phrase, None, **request) == ("nuitee_production", False)


@pytest.mark.parametrize("words,expected", [
    ("一个人，单程，要托运二十公斤的行李。", 20),
    ("每人 23 kg checked luggage", 23),
    ("一個人，托運行李二十五公斤", 25),
    ("这次不需要托运二十公斤行李", None),
    ("买一件20公斤的商品", None),
    ("不要托运，随身带七公斤", None),
    ("选第二个吧", None),
    ("20 kg or 25 kg of checked luggage", None),
    ("no checked bag, hand luggage 7kg", None),
    ("托运行李 120 公斤", None),
    ("托运行李 12.5 公斤", None),
])
def test_checked_weight_requires_unambiguous_customer_evidence(words, expected):
    from desk.flight_booking.itinerary_text import stated_checked_weight
    assert stated_checked_weight(words) == expected


def test_dates_can_be_given_in_reverse_order_without_swapping_legs():
    from desk.flight_booking.itinerary_text import interpret

    m, _, _ = interpret("往返，香港去羽田，15号回程，10号出发", None,
                        datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert (m["departure"], m["return_date"]) == ("2026-12-10", "2026-12-15")


def test_buyer_can_start_by_typing_the_test_inventory_name(desk, monkeypatch):
    c, runtime, _, lane = desk
    monkeypatch.setattr(runtime.flight_bookings, "enabled", False)
    first = send(c, "帮我查测试机票", "test-only-intro")
    assert first["live_flight_checkout"]["state"] == "no_source"
    result = send(c, "香港去羽田，10号出发，单程", "test-only-terms", first["conversation_id"])
    assert result["error"] == "FLIGHT_TEST_SELLER_UNAVAILABLE" and not lane.searches

def test_one_message_with_particles_bags_and_a_preceding_no_search_instruction():
    from desk.flight_booking.itinerary_text import interpret, recent_search_declined

    words = "帮我买一张机票，10号，香港飞羽田，一个人呢，20kg行李"
    draft, _, _ = interpret(words, None, datetime(2026, 12, 6, tzinfo=timezone.utc))
    assert (draft["departure"], draft["checked_bag_kg"]) == ("2026-12-10", 20)
    practice = [{"role": "user", "text": "我在练习描述行程，请不要查票、预订或者付款。"}]
    assert recent_search_declined(practice, "香港去羽田，10号出发，单程")
    assert not recent_search_declined(practice, words)

def test_first_valid_fares_appear_during_enrichment_and_cannot_be_approved(desk):
    c, _, model, lane = desk
    lane.enriching.add("HND")
    lane.bag_proven = True
    model.next_calls = [("live_flight_search", {**REQUEST, "destination": ["HND"]})]
    reply = send(c, "台北去羽田，19号出发，一个人，18公斤行李", "partial")
    card = reply["live_flight_checkout"]
    assert card["state"] == "searching" and "其余报价" in reply["message"]
    [early] = card["choices"]
    assert early["fare_minor"] == 82000 and not early["payable"]
    link = f"/api/assistant/flight-checkouts/{card['id']}/actions"
    params = {"conversation_id": reply["conversation_id"], "version": card["version"]}
    rejected = c.post(link, json={**params, "action": "select", "number": 1})
    assert rejected.status_code == 409
    assert len(lane.searches) == 1 and len(lane.gets) == 1
    lane.pending.add("HND")
    interim = c.post(link, json={**params, "action": "status"}).json()
    assert interim["state"] == "searching" and interim["choices"] == card["choices"]
    lane.enriching.clear()
    final = c.post(link, json={**params, "version": interim["version"], "action": "status"}).json()
    assert final["state"] == "offers" and final["choices"][0]["payable"]
    assert len(lane.searches) == 1

def test_timed_out_read_preserves_the_same_provider_search(desk):
    c, _, model, lane = desk
    lane.timed_out.add("HND")
    model.next_calls = [("live_flight_search", {**REQUEST, "destination": ["HND"]})]
    reply = send(c, "台北去羽田，19号出发，一个人，18公斤行李", "read-timeout")
    card = reply["live_flight_checkout"]
    assert card["state"] == "searching" and not card["choices"]
    assert card["routes"][0]["reason"] == "supplier_read_timed_out"
    res = c.post(f"/api/assistant/flight-checkouts/{card['id']}/actions",
                 json={"conversation_id": reply["conversation_id"], "version": card["version"], "action": "status"})
    assert res.status_code == 200 and res.json()["state"] == "offers"
    assert len(lane.searches) == 1 and len(lane.gets) == 2
