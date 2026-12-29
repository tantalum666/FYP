"""Recover the original goal without making a failed proposal executable."""

from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from desk.app import COOKIE
from fastapi.testclient import TestClient
from test_personal_plans import card, counts, decide, headers, send, w  # noqa: F401
from test_personal_shopping import CatalogPage, offer

FULL = "今天要做项目演示，帮我安排八次准备，每次两小时"
TIME = "那就两次，每次半小时吧"


def load_failure(world):
    result = send(world, FULL)
    assert result["kind"] == "clarify" and "放不下" in result["message"]
    assert not result.get("personal_plan") and counts(world) == (0, 0, 0)
    return result["schedule_options"]


def test_spoken_style_correction_then_verified_save(w):  # noqa: F811
    failed = load_failure(w)
    decide(w, failed, calendar=True, status=422)
    p = card(w, TIME)
    assert p["title"] == "项目演示" and len(p["events"]) == 2 and not w.model.requests
    assert all(
        datetime.fromisoformat(e["end_local"]) - datetime.fromisoformat(e["start_local"])
        == timedelta(minutes=30)
        for e in p["events"]
    )
    assert counts(w) == (0, 0, 0)
    key = uuid4().hex
    saved = decide(w, p, calendar=True, key=key)
    assert decide(w, p, calendar=True, key=key)["task_id"] == saved["task_id"]
    assert counts(w) == (1, 2, 1)


def test_recheck_availability_and_never_turn_a_shortage_into_a_partial_write(w):  # noqa: F811
    first = load_failure(w)
    assert first["choices"]
    previous = len(w.google)
    w.rows = [dict(start=dict(date="2030-04-18"), end=dict(date="2030-04-19"))]
    blocked = send(w, "试排", personal_control=dict(id=first["id"], action="adjust", number=1))
    assert not blocked.get("personal_plan") and not blocked["schedule_options"]["choices"]
    assert len(w.google) > previous
    assert counts(w) == (0, 0, 0)
    stale = send(w, "试排", personal_control=dict(id=first["id"], action="adjust", number=1))
    assert "失效" in stale["message"] and counts(w) == (0, 0, 0)


def test_an_offer_to_shorten_is_exact_and_not_a_new_permission(w):  # noqa: F811
    reply = send(w, "今天要做项目演示，安排三次准备，每次两小时")
    proposal = reply["schedule_options"]
    assert len(proposal["choices"]) == 2
    assert proposal["choices"][0]["sessions"] == 3 and proposal["choices"][0]["minutes"] < 120
    p = card(w, "选第一种吧")
    assert len(p["events"]) == 3
    for e in p["events"]:
        assert datetime.fromisoformat(e["end_local"]) - datetime.fromisoformat(
            e["start_local"]
        ) == timedelta(minutes=proposal["choices"][0]["minutes"])
    assert counts(w) == (0, 0, 0)


@pytest.mark.parametrize("cause", ["expired", "other", "new-topic", "wrong-option"])
def test_old_retry_cannot_drive_another_goal(w, cause):  # noqa: F811
    proposal = load_failure(w)
    number = 1
    if cause == "expired":
        w.now += timedelta(minutes=11)
    elif cause == "other":
        c = TestClient(w.c.app)
        c.cookies.set(COOKIE, w.rt.store.create_owner_session())
        res = c.post(
            "/api/assistant/messages",
            headers=headers(),
            json=dict(
                message="try",
                conversation_id=w.chat,
                personal_control=dict(id=proposal["id"], action="adjust", number=1),
            ),
        )
        assert res.status_code == 404
        return
    elif cause == "new-topic":
        send(w, "我的偏好")
    else:
        number = 9
    result = send(
        w, "试排", personal_control=dict(id=proposal["id"], action="adjust", number=number)
    )
    assert not result.get("personal_plan") and not result.get("schedule_options")
    assert counts(w) == (0, 0, 0)


def test_merchant_scope_does_not_expand_on_recovery(w, monkeypatch):  # noqa: F811
    searches = []

    def catalog(query, language):
        searches.append(query)
        return CatalogPage([offer("Adapter", 1200)], 1, None)

    monkeypatch.setattr(w.rt.shop_catalogue.api, "search_page", catalog)
    w.model.next_calls = [
        (
            "prepare_owner_plan",
            dict(
                kind="project",
                day="2030-04-18",
                sessions=8,
                minutes=120,
                items=[dict(query="adapter", quantity=2)],
            ),
        )
    ]
    result = send(w, "今天的展示，八次两小时，还帮我比价两个转接头，只做测试")
    assert result["schedule_options"] and not searches
    w.model.next_calls = []
    p = card(w, TIME)
    assert not searches and p["test_only"] and p["items"][0]["quantity"] == 2 and not p["complete"]
    next_p = card(w, "重新比价")
    assert (
        next_p["test_only"]
        and len(searches) == 1
        and searches[0].quantity == 2
        and searches[0].test_checkout
    )
    assert counts(w) == (0, 0, 0)
