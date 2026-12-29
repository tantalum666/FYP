"""The no-model fallback must not turn every request into a calendar edit."""

from datetime import UTC, datetime

from fastapi.testclient import TestClient
import pytest

from desk.app import create_app


@pytest.fixture
def local(tmp_path, monkeypatch):
    for key in ("DESK_NUITEE_SANDBOX_PROFILE", "DESK_NUITEE_PRODUCTION_PROFILE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DESK_TEXT_PROVIDER", "none")
    app = create_app(tmp_path, password="fixture", scheduler=False,
                     clock=lambda: datetime(2026, 12, 29, 1, 0, tzinfo=UTC), connector_configs=())
    client = TestClient(app, headers={"X-Desk-Request": "1"})
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    runtime = app.state.runtime
    assert not runtime.text_ai.config.valid()
    chat = None
    counter = 0

    def ask(words, lang="zh", **options):
        nonlocal chat, counter
        counter += 1
        answer = client.post(
            "/api/assistant/messages",
            headers={"X-Operation-Id": f"ask-{counter}"},
            json={"language": lang, "message": words, "conversation_id": chat, **options},
        ).raise_for_status().json()
        chat = answer.get("conversation_id")
        return answer

    yield ask
    assert not runtime.assistant.proposals()
    with runtime.store.connection() as db:
        for table in ("events", "tasks", "sandbox_hotel_checkouts", "computer_jobs"):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0


def test_hello_help_acknowledgement_and_unknown_stay_distinct(local):
    assert "我在" in local("你好 Alice")["message"]
    assert "待办" in local("你能做什么？")["message"]
    assert "不客气" in local("谢谢，先这样")["message"]
    assert "本地" in local("你能替我规划一下吗？")["message"]
    assert "本地" not in local("帮我建一个日程")["message"]
    assert "I'm here" in local("Hey Alice!", "en")["message"]


def test_unavailable_integrations_explain_the_missing_step(local):
    first = local("帮我订测试酒店")
    follow = local("广州四季，一位成人，1月7日入住，8日退房，中国籍")
    for message in (first["message"], follow["message"]):
        assert "测试" in message and "接通" in message and "生产" not in message
    assert "邮箱" in local("帮我看看今天的邮件")["message"]
    assert "邮箱" in local("查一下我的邮件")["message"]
    assert "连接" in local("发一封邮件")["message"]
    assert local("明天的日程")["kind"] == "brief"
