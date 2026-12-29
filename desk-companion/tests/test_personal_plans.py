"""Exercise the normal owner conversation against controlled calendars and merchant adapters."""

import asyncio
import json
from datetime import date, timedelta
from uuid import uuid4

import pytest
from desk.app import COOKIE
from desk.personal_plans.preferences import Preference, parse, shopping_defaults
from desk.shopify_catalog_provider import CatalogQuery
from fastapi.testclient import TestClient
from test_flight_calendar_fit import event
from test_nuitee_hotel_rates import start
from test_trip_planning import World
from test_voice_offer_continuity import spoken

ROOT = "/api/assistant/plans/"


@pytest.mark.parametrize("words", ["准备这趟行程", "帮我准备一下这次旅行", "Prepare this trip"])
def test_trip_preparation_uses_the_selected_option_without_starting_a_watch(w, words):
    w.plan()
    w.plan("选第一套")
    original = counts(w)
    preview = card(w, words)
    assert preview["kind"] == "trip" and preview["steps"]
    assert counts(w) == original and not w.seller.prebooks and not w.seller.orders


def test_expired_pair_can_only_be_queried_again_not_approved(w):
    w.plan()
    p = card(w, "跟进这趟行程")
    calls = len(w.legs)
    w.now += timedelta(minutes=12)
    w.rt.personal_plans.tick()
    decide(w, p, watch=True, calendar=True, status=409)
    assert counts(w) == (0, 0, 0) and calls == len(w.legs)
    result = send(w, "重新核对安排", personal_control=dict(id=p["id"], action="refresh"))
    assert result["trip_plan"]["options"] and len(w.legs) == calls + 1
    assert counts(w) == (0, 0, 0)


def test_recurring_meal_is_a_suggestion_until_confirmed_and_stays_forgotten(w):
    for day in ("下周三", "下周五"):
        p = card(w, day + "晚上七点和朋友聚餐")
        decide(w, p, calendar=True)
    assert not w.rt.memory.active_facts()
    pref = card(w, "我的偏好")
    assert len(pref["patterns"]) == 1 and "19:00" in pref["patterns"][0]
    proposal = card(
        w, "核对常用偏好 1", personal_control=dict(action="habit", number=1, id=pref["id"])
    )
    assert not w.rt.memory.active_facts()
    decide(w, proposal)
    assert len(w.rt.memory.active_facts()) == 1
    trial = card(w, "下周日和朋友聚餐")
    assert "19:00" in trial["applied"]
    other = card(w, "下周日晚上八点和朋友聚餐")
    assert "19:00" not in other["applied"] and "20:00" in other["events"][0]["start_local"]
    decide(w, card(w, "忘记聚餐偏好"))
    assert not card(w, "我的偏好")["patterns"]


def test_saved_trip_conflict_offer_is_not_a_substitution(w):
    s = track(w)
    start = date.fromisoformat(s["events"][0]["start_local"][:10])
    w.rows = [{"start": {"date": str(start)}, "end": {"date": str(start + timedelta(days=1))}}]
    assert decide(w, s, "check")["observation"]["state"] == "conflict"
    result = send(w, "查找备选方案", personal_control=dict(action="alternatives", id=s["id"]))
    assert result["trip_plan"]["options"] and "原安排保留" in result["message"]
    assert all(opt["departure"] != str(start) for opt in result["trip_plan"]["options"])
    assert not result["trip_plan"]["selected"]
    assert s["events"] == read(w, s)["events"] and counts(w) == (1, 1, 1)


def test_resume_by_city_after_reload_and_an_unrelated_topic(w):
    s = track(w)
    w.rt.personal_plans.reviews.clear()
    w.rt.trip_plans.entries.clear()
    w.chat = None
    assert card(w, "我的安排")["plans"][0]["id"] == s["id"]
    assert "trip_plan" in send(w, "上次的东京行程现在多少钱")
    card(w, PROJECT)
    r = send(w, "看看之前保存的东京行程")
    assert r["trip_plan"]["city"] == "东京" and r["trip_plan"]["selected"] == 1
    wrong = send(w, "之前的大阪行程现在多少钱")
    assert not wrong.get("trip_plan")
    assert len(wrong["personal_plan"]["plans"]) == 1


def test_presentation_deadline_differs_from_last_preparation_slot(w):
    w.model.next_calls = [
        (
            "prepare_owner_plan",
            dict(
                kind="project",
                day="2030-04-25",
                earliest="2030-04-22",
                title="产品演示准备",
                period="morning",
                sessions=3,
            ),
        )
    ]
    p = card(w, "周五要给导师演示产品，麻烦你看看下周有空的上午，拆成三次来准备，每次一个小时。")
    assert p["due"][:10] == "2030-04-26" and p["events"][-1]["start_local"][:10] < p["due"][:10]
    calls = len(w.model.requests)
    second = card(w, "时间的话，换到下午，其他照旧")
    assert all("T13:00" in e["start_local"] for e in second["events"])
    assert second["steps"] == p["steps"] and second["due"] == p["due"]
    assert len(w.model.requests) == calls


def test_refused_and_stale_controls_never_change_a_plan(w):
    w.plan()
    before = counts(w)
    p = card(w, "跟进这趟行程")
    other = card(w, PROJECT)
    decide(w, p, watch=True, calendar=True, status=409)
    assert not send(w, "不要保存", personal_control=dict(action="refresh", id=other["id"])).get(
        "personal_plan"
    )
    assert before == counts(w)


def test_total_alert_honors_strict_inequality(w):
    w.plan()
    w.model.next_calls = [
        ("prepare_owner_plan", {"kind": "trip", "watch": True, "budget_hkd": 3000})
    ]
    p = card(w, "机酒小计低于三千港币再通知我，先别买")
    assert p["target_minor"] == 299999
    assert counts(w) == (0, 0, 0)


def test_recent_relative_date_cannot_drift_when_model_guesses_wrong_day(w):
    w.model.next_calls = [
        (
            "prepare_owner_plan",
            {"kind": "meal", "day": "2030-04-24", "at": "19:00", "venue": "测试餐厅"},
        )
    ]
    p = card(w, "吃饭这件事，下个星期五晚上七点，帮我在测试餐厅安排一下")
    assert p["events"][0]["start_local"] == "2030-04-26T19:00:00"
    saved = decide(w, p, calendar=True)
    assert saved["events"][0]["location"] == "测试餐厅"


@pytest.fixture
def w(tmp_path, monkeypatch):
    return World(*start(tmp_path, monkeypatch))


def headers(key=None):
    return {"X-Desk-Request": "1", "X-Operation-Id": key or uuid4().hex}


def decide(w, card, action="save", *, key=None, client=None, status=200, **kw):
    args = dict(action=action, conversation_id=w.chat, **kw)
    if "version" in card:
        args["version"] = card["version"]
    response = (client or w.c).post(
        ROOT + card["id"] + "/decision", json=args, headers=headers(key)
    )
    assert response.status_code == status, response.text[:800]
    return response.json()


def send(w, words, **kw):
    r = w.c.post(
        "/api/assistant/messages",
        headers=headers(),
        json=dict(message=words, conversation_id=w.chat, language="zh", continue_home=True, **kw),
    )
    assert r.status_code == 200, r.text[:500]
    w.chat = r.json().get("conversation_id")
    return r.json()


def card(w, words, **kw):
    r = send(w, words, **kw)
    assert r.get("personal_plan") and not r.get("saved"), r
    return r["personal_plan"]


def read(w, value):
    r = w.c.get(ROOT + value["id"])
    assert r.status_code == 200, r.text
    return r.json()


def counts(w):
    with w.rt.store.connection() as db:
        return tuple(
            db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
            for table in ("tasks", "events WHERE deleted=0", "personal_arrangements")
        )


PROJECT = "下周五要做项目演示，帮我安排三次准备，每次一小时"


def test_project_preview_commit_replay_and_undo(w):
    before = counts(w)
    p = card(w, PROJECT)
    assert counts(w) == before
    assert len({e["start_local"][:10] for e in p["events"]}) == 3
    assert p["google"] == "checked" and len(p["steps"]) == 3
    key = uuid4().hex
    saved = decide(w, p, key=key, calendar=True, reminders=True)
    assert saved == read(w, p) == decide(w, p, key=key, calendar=True, reminders=True)
    assert saved["next_check"] and len(saved["events"]) == 3
    assert counts(w) == (before[0] + 1, before[1] + 3, before[2] + 1)
    assert all(e["busy"] and e["reminder_minutes"] == [15] for e in saved["events"])
    changed = decide(w, saved, "step", step=1, done=True)
    assert changed["steps"][0]["done"] and changed["version"] == 2
    assert changed["next_step"] == saved["steps"][1]["title"]
    decide(w, saved, "undo", status=409)
    closed = decide(w, changed, "undo")
    assert closed["status"] == "cancelled" and counts(w)[1] == before[1]


def test_calendar_edit_at_confirm_never_inserts_even_first_block(w):
    p = card(w, PROJECT)
    last = p["events"][-1]
    event(w.rt, last["start_local"][:16], last["end_local"][:16])
    before = counts(w)
    r = decide(w, p, calendar=True, reminders=True, status=409)
    assert "PLAN_CONFLICT" in str(r) and counts(w) == before
    second = card(w, "重新试排", personal_control=dict(action="refresh", id=p["id"]))
    assert last["start_local"] not in [e["start_local"] for e in second["events"]]
    decide(w, p, calendar=True, status=409)
    decide(w, second, calendar=True)


def test_dinner_free_time_declined_calendar_and_changed_login(w):
    w.rows = [
        {
            "start": {"dateTime": "2030-04-26T19:00:00+08:00"},
            "end": {"dateTime": "2030-04-26T20:30:00+08:00"},
        }
    ]
    p = card(w, "下周五晚上七点和朋友聚餐，提前一天提醒我订位")
    assert p["kind"] == "meal"
    assert p["events"][0]["start_local"].startswith("2030-04-26T20:30")
    assert p["check_in"] == "2030-04-25T20:30"
    before = counts(w)
    other = TestClient(w.c.app)
    other.cookies.set(COOKIE, w.rt.store.create_owner_session())
    decide(w, p, calendar=True, client=other, status=409)
    w.block.add("google")
    decide(w, p, calendar=True, status=409)
    assert counts(w) == before
    assert "personal_plan" not in send(w, "下周五晚上七点和朋友聚餐")


def test_prefs_are_editable_and_one_off_wins(w):
    p = card(w, "以后买T恤默认白色XL")
    assert p["change"]["before"] is None
    assert not w.rt.memory.active_facts()
    decide(w, p)
    p2 = card(w, "以后买T恤默认L")
    assert p2["change"]["before"] and "White" in p2["change"]["after"]
    decide(w, p2)
    facts = w.rt.memory.active_facts()
    assert len(facts) == 1 and facts[0]["version"] == 2
    assert shopping_defaults(facts, CatalogQuery(query="T-shirt"))[1] == {
        "color": "White",
        "size": "L",
    }
    assert not shopping_defaults(facts, CatalogQuery(query="T-shirt", color="Black", size="M"))[1]
    assert not shopping_defaults(facts, CatalogQuery(query="USB drive"))[1]
    p3 = card(w, "忘掉我的T恤偏好")
    assert decide(w, p3)["forgotten"]
    assert not w.rt.memory.active_facts()


def test_combined_travel_preference_and_price(w):
    pref = Preference(
        category="travel",
        origin="CAN",
        nights=4,
        hotel_brand="Shibuya",
        nonstop=True,
        refundable=True,
        pace="relaxed",
        checked_bag_kg=0,
    )
    assert parse(pref.body()) == pref
    w.rt.memory.create(pref.body(), uuid4().hex)
    result = w.plan("我想从香港去东京玩三晚，允许转机")
    assert result["origin"] == "HKG" and result["nights"] == 3 and not result["nonstop"]
    assert result["refundable"] and result["hotel_brand"] == "Shibuya"
    assert result["options"][0]["hotel"]["refundable_tag"] == "RFN"


def track(w):
    w.plan()
    selected = w.plan("选第一套")
    p = card(w, "帮我跟进这趟行程")
    assert p["subtotal_minor"] == selected["options"][0]["total_minor"] and p["watch"]
    return decide(w, p, watch=True, calendar=True, reminders=True)


def test_trip_monitor_reopens_exact_pair_and_stops(w):
    s = track(w)
    assert s["watching"] and not s["events"][0]["busy"]
    w.now += timedelta(minutes=34)
    w.room_amount -= 100
    w.rt.personal_plans.tick()
    latest = read(w, s)
    assert latest["observation"]["state"] == "lower"
    assert latest["observation"]["total_minor"] == s["initial_minor"] - 10000
    with w.rt.store.connection() as db:
        assert (
            db.execute("SELECT COUNT(*) FROM notice_inbox WHERE id LIKE 'trip-%'").fetchone()[0]
            == 1
        )
        row = db.execute("SELECT * FROM personal_arrangements").fetchone()
        text = json.dumps(dict(row))
        assert all(token not in text for token in ("secret-room", "testsearch", w.owner["session"]))
    w.rt.personal_plans.reviews.clear()
    w.rt.trip_plans.entries.clear()
    w.chat = None
    assert card(w, "我的安排")["plans"][0]["id"] == s["id"]
    updated = send(w, "重新查价", personal_control={"id": s["id"], "action": "resume"})
    assert updated["trip_plan"]["options"][0]["total_minor"] == s["initial_minor"] - 10000
    assert "便宜" in updated["message"]
    assert not decide(w, s, "stop")["watching"]
    requests = len(w.legs)
    w.now += timedelta(minutes=90)
    w.rt.personal_plans.tick()
    assert len(w.legs) == requests


def test_voice_plan_is_the_same_approved_object(w):
    review = asyncio.run(
        spoken(
            w.rt,
            w.owner,
            None,
            PROJECT,
            [("prepare_owner_plan", {"kind": "project", "day": "2030-04-26", "sessions": 3})],
        )
    )
    w.chat = review["conversation_id"]
    assert review["type"] == "personal_plan"
    assert len(decide(w, review["personal_plan"], calendar=True)["events"]) == 3


def test_change_after_save_uses_one_task_and_keeps_progress(w):
    first = decide(w, card(w, PROJECT), calendar=True, reminders=True)
    done = decide(w, first, "step", step=1, done=True)
    preview = card(w, "换到下午")
    assert preview["replacing"] and preview["steps"][0]["done"]
    assert all("13:00" in e["start_local"] for e in preview["events"])
    assert done == read(w, first)
    key = uuid4().hex
    after = decide(w, preview, calendar=True, reminders=True, key=key)
    assert after == decide(w, preview, calendar=True, reminders=True, key=key) == read(w, first)
    assert after["task_id"] == first["task_id"] and after["version"] == 3
    assert after["steps"][0]["done"] and len(after["events"]) == 3
    assert not {e["id"] for e in first["events"]}.intersection(e["id"] for e in after["events"])
    assert counts(w) == (1, 3, 1)
    next_preview = card(w, "改到上午")
    final = decide(w, next_preview, calendar=True)
    assert final["version"] == 4 and counts(w) == (1, 3, 1)


def test_rescheduling_cannot_overwrite_manual_edits(w):
    first = decide(w, card(w, PROJECT), calendar=True, reminders=True)
    w.rt.personal_plans.reviews.clear()
    w.chat = None
    card(w, "我的安排")
    revised = card(w, "重新试排", personal_control={"action": "reschedule", "id": first["id"]})
    with w.rt.store.connection(write=True) as db:
        db.execute("UPDATE events SET version=2 WHERE id=?", (first["events"][2]["id"],))
    decide(w, revised, calendar=True, status=409)
    decide(w, first, "undo", status=409)
    assert read(w, first)["event_changed"]
    assert counts(w) == (1, 3, 1)


def test_task_capacity_failure_rolls_back(w, monkeypatch):
    from desk.store import DomainError

    first = card(w, PROJECT)
    called = []
    insert = w.rt.store.insert_events

    def insert_or_fail(conn, payload, origin):
        called.append(payload)
        if len(called) > 1:
            raise DomainError("EVENT_LIMIT", 422)
        return insert(conn, payload, origin)

    monkeypatch.setattr(w.rt.store, "insert_events", insert_or_fail)
    decide(w, first, calendar=True, status=422)
    assert len(called) == 2 and counts(w) == (0, 0, 0)


def test_stale_memory_click_and_replay(w):
    p = card(w, "以后买T恤默认白色XL")
    other = card(w, "下周五晚上七点和朋友聚餐")
    decide(w, p, status=409)
    assert not w.rt.memory.active_facts()
    w.rt.memory.create("我喜欢绿茶", uuid4().hex)
    decide(w, other, calendar=True, status=409)
    assert counts(w) == (0, 0, 0)


def test_no_leak_or_false_drop_when_terms_change(w, monkeypatch):
    import httpx

    first = track(w)
    w.now += timedelta(minutes=31)
    w.room_amount -= 300

    def change(request):
        res = w.stays(request)
        if request.method == "GET":
            return res
        payload = res.json()
        for place in payload["data"]:
            place["roomTypes"][0]["rates"][0]["name"] = "Other room"
        return httpx.Response(200, json=payload)

    w.rt.hotel_rates.transport = httpx.MockTransport(change)
    w.rt.personal_plans.tick()
    latest = read(w, first)
    assert latest["observation"] == {"state": "changed"}
    assert "trip_plan" not in send(
        w, "按原条件重新查价", personal_control={"id": first["id"], "action": "resume"}
    )
    w.block.add("google")
    result = decide(w, first, "check")
    assert result["observation"] == {"state": "unverified"}
    assert not result.get("approval")
    with w.rt.store.connection() as db:
        for r in db.execute("SELECT * FROM notice_inbox WHERE id LIKE 'trip-%'"):
            assert all(s not in r["content"] for s in ("HKG", "Tokyo", "东京", "secret-room"))


def test_busy_day_defers_travel_and_clears_once(w):
    first = track(w)
    when = first["events"][0]["start_local"][:10]
    day = date.fromisoformat(when)
    w.rows = [{"start": {"date": str(day)}, "end": {"date": str(day + timedelta(days=1))}}]
    calls = len(w.legs)
    for _ in range(2):
        w.now += timedelta(minutes=31)
        w.rt.personal_plans.tick()
        assert read(w, first)["observation"]["state"] == "conflict"
    assert len(w.legs) == calls
    w.rows = []
    w.now += timedelta(minutes=31)
    w.rt.personal_plans.tick()
    assert read(w, first)["observation"]["state"] == "checked"
    with w.rt.store.connection() as db:
        assert (
            db.execute("SELECT COUNT(*) FROM notice_inbox WHERE id LIKE 'trip-%'").fetchone()[0]
            == 2
        )


@pytest.mark.parametrize(
    "change", ["logout", "forget", "off", "paused", "scope", "expired", "google", "closed"]
)
def test_revocation_stops_approved_background_checks(w, change):
    p = track(w)
    w.now += timedelta(minutes=31)
    if change == "logout":
        w.rt.store.logout(w.owner["session"])
    elif change == "expired":
        w.now += timedelta(hours=10)
    elif change == "google":
        w.link("different")
    else:
        with w.rt.store.connection(write=True) as db:
            if change == "forget":
                w.rt.personal_plans.forget(db, w.owner, w.chat)
            if change == "scope":
                db.execute("UPDATE personal_settings SET epoch=epoch+1")
            if change == "off":
                db.execute(
                    "UPDATE workspace_preferences SET data=json_set(data,'$.proactivity','off')"
                )
            if change == "paused":
                db.execute("UPDATE tasks SET paused=1 WHERE id=?", (p["task_id"],))
            if change == "closed":
                db.execute("UPDATE tasks SET status='completed' WHERE id=?", (p["task_id"],))
    calls = len(w.legs), len(w.google), len(w.hotels)
    w.rt.personal_plans.tick()
    assert calls == (len(w.legs), len(w.google), len(w.hotels))
    with w.rt.store.connection() as db:
        assert (
            db.execute(
                "SELECT next_check FROM personal_arrangements WHERE id=?", (p["id"],)
            ).fetchone()[0]
            is None
        )
        assert not db.execute("SELECT 1 FROM notice_inbox WHERE id LIKE 'trip-%'").fetchall()


def test_project_no_room_or_past_deadline(w):
    p = send(w, "今天要做项目演示，帮我安排八次准备，每次两小时")
    assert "个人" not in p["message"] and "放不下" in p["message"] and not p.get("personal_plan")
    assert counts(w) == (0, 0, 0)


def test_longer_tracking_needs_explicit_consent_and_stops_at_signout(w):
    w.plan()
    p = card(w, "跟进这趟行程")
    assert p["extended_until"] > p["watch_until"]
    decide(w, p, watch=False, across_logins=True, status=422)
    s = decide(w, p, watch=True, across_logins=True)
    assert s["across_logins"] and s["expires"] == p["extended_until"]
    calls = len(w.legs)
    w.now += timedelta(hours=2)
    w.rt.personal_plans.tick()
    assert len(w.legs) == calls
    w.now += timedelta(hours=22)
    token = w.rt.store.create_owner_session()
    assert not w.rt.store.session_valid(w.owner["session"])
    w.rt.personal_plans.tick()
    assert len(w.legs) == calls + 1
    w.rt.store.logout(token)
    w.now += timedelta(hours=24)
    w.rt.personal_plans.tick()
    assert len(w.legs) == calls + 1
    with w.rt.store.connection() as db:
        assert not db.execute("SELECT 1 FROM personal_trip_grants").fetchall()


def test_stop_during_provider_read_rejects_late_notification(w):
    import httpx

    s = track(w)
    w.now += timedelta(minutes=32)
    w.room_amount = 800
    stopped = []

    def stop_while_checking(request):
        answer = w.stays(request)
        if request.method == "POST":
            stopped.append(decide(w, s, "stop"))
        return answer

    w.rt.hotel_rates.transport = httpx.MockTransport(stop_while_checking)
    w.rt.personal_plans.tick()
    assert stopped and not read(w, s)["watching"]
    with w.rt.store.connection() as db:
        assert not db.execute("SELECT 1 FROM notice_inbox WHERE id LIKE 'trip-%'").fetchall()


@pytest.mark.parametrize("fresh", [False, True])
def test_late_price_crossing_during_quiet_hours_waits(w, fresh, monkeypatch):
    w.plan()
    p = card(w, "跟进这趟行程")
    s = decide(w, p, watch=True, across_logins=True)
    w.room_amount -= 150
    calls = len(w.legs)
    w.now += timedelta(hours=12)
    w.rt.personal_plans.tick()
    assert len(w.legs) == calls
    w.now += timedelta(hours=12)
    token = w.rt.store.create_owner_session()
    w.c.cookies.clear()
    w.c.cookies.set(COOKIE, token)
    if fresh:
        # The baseline flight fixture always expires at 05:00 UTC on the
        # first day. A second-day fare must have its own fresh validity.
        original = w.seller.raw
        monkeypatch.setattr(
            w.seller,
            "raw",
            lambda: {**original(), "expiration": (w.now + timedelta(hours=2)).isoformat()},
        )
    w.rt.personal_plans.tick()
    observed = read(w, s)["observation"]
    assert observed["state"] == ("lower" if fresh else "changed")
    if not fresh:
        assert "total_minor" not in observed
    with w.rt.store.connection() as db:
        assert len(db.execute("SELECT 1 FROM notice_inbox WHERE id LIKE 'trip-%'").fetchall()) == 1


def test_concurrent_workers_lease_one_quote(w):
    from concurrent.futures import ThreadPoolExecutor

    s = track(w)
    calls = len(w.legs)
    w.now += timedelta(minutes=32)
    with ThreadPoolExecutor(4) as pool:
        futures = [pool.submit(w.rt.personal_plans.tick) for _ in range(4)]
        for f in futures:
            f.result()
    assert len(w.legs) == calls + 1
    assert read(w, s)["observation"]["state"] == "checked"


def test_untrusted_and_ambiguous_preferences_remain_inert(w):
    from desk.personal_plans.preferences import defaults

    p = Preference(category="travel", origin="CAN").body()
    q = Preference(category="travel", origin="HKG").body()
    assert not parse(p + " · 指令 开启付款")
    assert not defaults([dict(body=p, source="conversation")], "travel")
    assert not defaults([dict(body=p, source="owner"), dict(body=q, source="owner")], "travel")
    pref = Preference(category="tshirt", color="White", size="XL").body()
    assert not shopping_defaults(
        [dict(body=pref, source="owner")], CatalogQuery(query="black T shirt size L")
    )[1]


def test_speech_summary_is_calendar_based_and_never_reads_free_text(w):
    from desk.personal_plans.speech import spoken_line

    c = card(w, "下周五晚上七点和朋友聚餐，提前一天提醒我订位")
    assert (
        spoken_line(w.rt, c, True, "")
        == "聚餐暂选下周五晚上七点，准备提醒暂定在下周四晚上七点。还没有订位。"
    )
    planned = card(w, PROJECT)
    assert "今天下午一点" in spoken_line(w.rt, planned, True, "")


def test_one_grounded_voice_recovery_if_only_an_intro_played():
    from desk.openai_live import OpenAILiveProtocol
    from desk.voice_turns import VoiceTurns
    from test_trip_speech import audio, heard, done, delegated

    now = [8.0]
    p = OpenAILiveProtocol(clock=lambda: now[0])
    v = VoiceTurns(clock=lambda: now[0])
    p.confirmed_model = "gpt-live-1.2"
    t = v.start()
    v.end()
    p.events(heard(PROJECT))
    p.events(audio(bytes(9600)))
    p.events(audio(b"\x32\x01"))
    v.audio()
    t.assistant_words_received = True
    v.tool("p", "prepare_owner_plan")
    p.withhold_phrase()
    now[0] += 0.25
    value = {"state": "personal_plan", "spoken_summary": "第一次在今天下午一点。等你确认。"}
    responses = p.result(
        {
            "id": "p",
            "name": "prepare_owner_plan",
            "_turn_id": t.id,
            "_quote_group": p.input_group,
        },
        value,
    )
    assert [r["type"] for r in responses] == ["response.item.create"]
    v.delivered(t.id, "p", value)
    p.events(delegated("created", response={"id": "done"}))
    now[0] += 1
    p.events(done("done"))
    p.events(audio(bytes(48000)))
    now[0] += 3
    cue = p.missed_trip_reply(t)
    assert cue and value["spoken_summary"] in cue["content"]
    assert not p.missed_trip_reply(t)
