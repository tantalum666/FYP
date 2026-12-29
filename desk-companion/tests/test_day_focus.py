"""User-visible day priorities. Real app and storage with controlled time and calendar access."""

from datetime import UTC, datetime, timedelta
import json

from fastapi.testclient import TestClient
import pytest

from desk.app import create_app
from desk.schemas import CreateEvents, EventInput, SettingsInput
from desk.tasks import TaskAction, TaskInput, TaskStep
from desk.trip_planning import availability
from session_protocol_fixture import install_session_protocol
from test_mail_reply_reminder import follow, simulate

HEADERS = {"X-Desk-Request": "1"}


def owner(app):
    client = TestClient(app, headers=HEADERS)
    client.post(
        "/api/session", json={"username": "owner", "password": "fixture"}
    ).raise_for_status()
    return client


@pytest.fixture
def day(tmp_path):
    now = datetime(2026, 12, 29, 1, 30, 12, tzinfo=UTC)
    app = create_app(tmp_path, password="fixture", scheduler=False, clock=lambda: now)
    runtime = app.state.runtime
    client = owner(app)
    model = install_session_protocol(runtime)
    runtime.tasks.create(
        TaskInput(title="Example overdue", due_local=datetime(2026, 12, 29, 8)),
        "s",
        origin="sample",
    )
    task = runtime.tasks.create(
        TaskInput(
            title="Demo",
            due_local=datetime(2026, 12, 29, 11),
            status="in_progress",
            steps=[
                TaskStep(title="Already checked", done=True),
                TaskStep(title="Practice presenting"),
            ],
            next_step="Already checked",
        ),
        "p",
    )["task"]
    runtime.tasks.create(
        TaskInput(
            title="Room",
            status="waiting",
            waiting_for="Tutor",
            due_local=datetime(2026, 12, 29, 10),
        ),
        "w",
    )
    runtime.store.create(
        CreateEvents(
            event=EventInput(
                title="Meeting",
                start_local=datetime(2026, 12, 29, 10),
                end_local=datetime(2026, 12, 29, 10, 50),
                timezone="Asia/Hong_Kong",
            )
        ),
        "t",
    )
    return runtime, client, model, task


def say(client, key, message="今天最该先做什么？", chat=None):
    return client.post(
        "/api/assistant/messages",
        headers={"X-Operation-Id": key},
        json={"message": message, "language": "zh", "conversation_id": chat},
    )


def test_prioritize_existing_step_then_adjust_window_without_writing(day):
    runtime, c, model, task = day
    revision = runtime.store.revision()
    answer = say(c, "one").raise_for_status().json()
    f = answer["day_focus"]
    assert f["primary"]["id"] == task["id"] and f["primary"]["next_step"] == "Practice presenting"
    assert f["waiting"]["for"] == "Tutor" and f["next_event"]["time"] == "10:00"
    assert f["slot"] == dict(start="09:31", end="09:56", minutes=25)
    assert f["google"] == "not_connected" and "Example overdue" not in json.dumps(answer)
    second = say(c, "two", "其实我只有十五分钟", answer["conversation_id"]).json()
    assert second["day_focus"]["slot"] == dict(start="09:31", end="09:46", minutes=15)
    assert not model.requests and not runtime.assistant.proposals()
    assert revision == runtime.store.revision()
    with runtime.store.connection() as db:
        rows = [row[0] for row in db.execute("SELECT result FROM assistant_replies")]
        assert not any("Practice presenting" in row or "Tutor" in row for row in rows)
    # A topic change breaks the short follow-up window.
    say(c, "three", "聊点别的", answer["conversation_id"])
    assert "day_focus" not in say(c, "four", "只有十分钟", answer["conversation_id"]).json()
    assert model.creations


@pytest.mark.parametrize("follow_up", [
    "I only have 15 minutes.",
    "I've got 15 minutes left.",
    "I have 15 mins.",
    "那只有15分钟呢",
])
def test_duration_followup_after_opening_a_task_stays_on_the_same_priority(day, follow_up):
    runtime, c, model, task = day
    first = say(c, "overview", "What should I work on first today?").raise_for_status().json()
    assert first["day_focus"]["slot"]["minutes"] == 25
    runtime.tasks.detail(task["id"])
    adjusted = say(c, "changed", follow_up, first["conversation_id"]).raise_for_status().json()
    assert adjusted["day_focus"]["slot"]["minutes"] == 15
    assert adjusted["day_focus"]["primary"]["id"] == task["id"]
    assert not model.requests and not runtime.assistant.proposals()


def test_another_login_cannot_resume_a_private_overview(day):
    rt, c, model, task = day
    first = say(c, "once").json()
    assert say(owner(c.app), "once").status_code == 404
    rt.tasks.action(task["id"], TaskAction(action="complete", expected_version=1), "finish")
    replay = say(c, "once").json()
    assert replay["conversation_id"] == first["conversation_id"]
    assert "primary" not in replay["day_focus"] and "Demo" not in str(replay)
    rt.store.update_settings(
        SettingsInput(expected_version=1, timezone="Asia/Hong_Kong", hide_private=True), "hide"
    )
    hidden = say(c, "once")
    assert "Tutor" not in hidden.text and not model.requests


@pytest.mark.parametrize("status", ["unavailable", "reconnect", "checked"])
def test_busy_remote_time_and_uncertain_read_never_become_free(day, monkeypatch, status):
    rt, c, _, _ = day
    start = rt.store.clock() - timedelta(minutes=2)
    monkeypatch.setattr(
        availability,
        "remote_busy",
        lambda *args: (((start, start + timedelta(minutes=40)),), status),
    )
    focus = say(c, "first", "I have 15 minutes. What should I do first today?").json()["day_focus"]
    assert focus["google"] == status and "slot" not in focus


def test_existing_followup_projects_only_the_task(day):
    r, c, model, _ = day
    result = follow((r, c), "sample-venue", "f")
    simulate((r, c))
    reply = say(c, "next").json()
    assert reply["day_focus"]["mail"]["id"] == result["task_id"]
    assert not any(s in str(reply) for s in ("@", "Friday after", "message_ids", "fingerprint"))
    assert not model.requests


def test_sol_and_live_read_tool_rank_the_same_first_step_without_real_calls(day):
    from desk.tool_policy import execute_tool
    from desk.app import COOKIE

    rt, c, model, task = day
    model.next_calls = [("plate_summary", {"window": "today", "focus_minutes": 15})]
    say(c, "complex", "如果我今天突然多出了一刻钟，最值得推进的是哪件事？").raise_for_status()
    assert len(model.functions) == 1
    content = json.dumps(model.functions[0])
    assert "Practice presenting" in content and "Example overdue" not in content
    v = execute_tool(
        rt,
        "plate_summary",
        {"window": "today", "focus_minutes": 15},
        "v1",
        scope="call",
        principal={"kind": "owner", "session": c.cookies[COOKIE]},
        channel="voice",
    )
    assert v["focus"]["primary"]["id"] == task["id"] and v["focus"]["slot"]["minutes"] == 15
    assert not rt.assistant.proposals()


def test_voice_dispatch_checks_the_same_busy_window_without_sharing_session(day, monkeypatch):
    import asyncio
    from desk.app import COOKIE
    from desk.tool_dispatch import ToolDispatcher

    runtime, client, _, task = day
    owner = {"kind": "owner", "id": "owner", "session": client.cookies[COOKIE]}
    busy = runtime.store.clock() - timedelta(minutes=2)
    reads = []

    def calendar(rt, who, start, end):
        reads.append(who == owner)
        return ((busy, busy + timedelta(minutes=40)),), "checked"

    monkeypatch.setattr(availability, "remote_busy", calendar)

    async def run():
        dispatcher = ToolDispatcher(runtime, "voice-focus", principal=owner)
        try:
            dispatcher.submit({"id": "check", "name": "plate_summary",
                               "arguments": {"window": "today", "focus_minutes": 15}})
            _, result = await asyncio.wait_for(dispatcher.results.get(), 3)
            assert reads == [True]
            assert result["focus"]["primary"]["id"] == task["id"]
            assert "slot" not in result["focus"] and result["focus"]["google"] == "checked"
            assert owner["session"] not in json.dumps(result)
        finally:
            await dispatcher.close()

    asyncio.run(run())


def test_home_and_conversation_share_priority_and_never_repeat_checked_steps(day):
    rt, c, _, task = day
    preview = c.get("/api/workspace").json()["tasks"]["preview"]
    assert preview[0]["id"] == task["id"] and preview[1]["status"] == "waiting"
    data = {key: task[key] for key in TaskInput.model_fields}
    data["steps"] = [dict(s, done=True) for s in task["steps"]]
    rt.tasks.action(task["id"], TaskAction(
        action="update", expected_version=1, task=TaskInput.model_validate(data),
    ), "done-steps")
    observed = say(c, "now").json()
    assert "Already checked" not in observed["message"]
    focus = observed["day_focus"]
    assert focus["primary"]["checklist_done"] and not focus.get("slot")
    assert rt.tasks.detail(task["id"])["task"]["status"] == "in_progress"


def test_rechecking_spends_only_the_original_time_left_even_on_replayed_read(day):
    rt, c, model, _ = day
    stamp = rt.store.clock()
    first = say(c, "short", "今天先做什么？我只有15分钟").json()
    chat = first["conversation_id"]
    assert first["day_focus"]["slot"]["end"] == "09:46"
    rt.store.clock = lambda: stamp + timedelta(minutes=6)
    for key, message in (("check", "重新核对今天的安排"), ("short", "今天先做什么？我只有15分钟")):
        repeat = say(c, key, message, chat if key == "check" else None).json()
        assert repeat["day_focus"]["slot"] == {"start": "09:37", "end": "09:46", "minutes": 9}
    rt.store.clock = lambda: stamp + timedelta(minutes=17)
    expired = say(c, "past", "Recheck today’s priorities", chat).json()
    assert not expired.get("day_focus", {}).get("slot") and "这段时间" in expired["message"]
    new = say(c, "another", "我现在有十分钟", chat).json()
    assert new["day_focus"]["slot"]["minutes"] == 10
    assert not model.requests


@pytest.mark.parametrize(("words", "minutes"), [
    ("我只有15分钟，今天最需要先做什么？", 15),
    ("我现在只有一刻钟先做点啥好", 15),
    ("今天我应该优先处理哪件事？就剩十分钟", 10),
    ("現在最應該先做什麼？我只有半小時", 30),
    ("What’s my top priority? I've got 15 mins left.", 15),
    ("I have 15 minutes left what should I tackle first?", 15),
    ("I only have 15 minutes.", None),
    ("I have 15 minutes. Please confirm the booking.", None),
    ("我只有15分钟，帮我给酒店发消息", None),
    ("只有十分钟先做什么再去买票", None),
    ("I have 20 minutes. What should I do first? Book the flight.", None),
    ("我有15分钟和20分钟，先处理什么", None),
])
def test_priority_request_requires_the_whole_utterance(words, minutes):
    from desk.day_focus import intent

    assert intent(words, None) == minutes
