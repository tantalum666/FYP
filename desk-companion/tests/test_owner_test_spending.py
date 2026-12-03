"""An operator-enabled owner test records costs without sharing the exemption."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from desk.app import create_app
from desk.openai_calendar_allowance import renew
from desk.openai_spend import DailySpend, HONG_KONG, TEXT_SESSION, USD, VOICE, provision
from desk.store import DomainError


def test_owner_can_start_with_empty_day_and_month_and_keep_real_usage(tmp_path):
    path = tmp_path / "private" / "spending.sqlite3"
    provision(path, start="2026-12-01", through="2026-12-01", share=USD)
    now = datetime(2026, 12, 3, 22, 26, tzinfo=HONG_KONG)
    book = DailySpend(path, lambda: now, owner_testing=True)
    renew(book, start="2026-12-02", through="2026-12-08", daily=USD, monthly=USD,
          day_opening=USD, month_opening=USD, statement="2"*64)
    assert book.summary()["available_usd"] == 0
    with book.owner_request(True):
        book.reserve("call", "voice", VOICE, seconds=625)
        book.usage(["call"], VOICE + USD)
        with pytest.raises(DomainError, match="ATTEMPT_REUSED"):
            book.reserve("call", "voice", VOICE)
        with ThreadPoolExecutor(1) as pool:
            with pytest.raises(DomainError, match="MONTHLY_BUDGET"):
                pool.submit(book.reserve, "scheduled", "responses", 1).result()
    # A receipt can arrive after its originating request or process has finished.
    DailySpend(path, lambda: now).usage(["call"], VOICE + USD, final=True)
    assert book.summary()["observed_usage_estimate_usd"] == 3.5
    assert book.summary()["owner_tests_uncapped"]
    with book.owner_request(False), pytest.raises(DomainError, match="MONTHLY_BUDGET"):
        book.reserve("unattended", "responses", 1)


def test_user_can_continue_at_midnight_with_scope_and_original_term_intact(tmp_path):
    now = [datetime(2026, 12, 3, 23, 59, 58, tzinfo=HONG_KONG)]
    path = tmp_path / "private" / "spend.sqlite3"
    provision(path, start="2026-12-01", through="2026-12-05", share=USD)
    book = DailySpend(path, lambda: now[0], owner_testing=True)
    with book.owner_request(True):
        book.reserve("input", "session_input", TEXT_SESSION + 1, scope="chat")
        now[0] += timedelta(seconds=5)
        book.active("input")
        book.reserve("tool", "session_function", TEXT_SESSION + 1, scope="chat")
        book.usage(["input", "tool"], USD, final=True)
        with pytest.raises(DomainError, match="PERIOD_CLOSED"):
            book.active("input")
        now[0] = now[0].replace(day=5, hour=23, minute=59)
        with pytest.raises(DomainError, match="DAY_END"):
            book.reserve("out-of-term", "voice", VOICE)


def test_disabled_or_non_owner_requests_cannot_enable_the_policy(tmp_path, monkeypatch):
    path = tmp_path / "private" / "spend.sqlite3"
    provision(path, start="2026-12-01", through="2026-12-31", share=USD, opening=USD)
    def now():
        return datetime(2026, 12, 3, 22, tzinfo=HONG_KONG)
    standard = DailySpend(path, now)
    with standard.owner_request(True), pytest.raises(DomainError, match="DAILY_BUDGET"):
        standard.reserve("default", "voice", VOICE)
    monkeypatch.setenv("DESK_OPENAI_OWNER_TESTING", "meter_only")
    monkeypatch.setenv("DESK_OPENAI_DAILY_LEDGER", str(path))
    monkeypatch.setenv("DESK_TEXT_DAILY_CAP", "1")
    runtime = create_app(tmp_path / "desk", password="fixture", scheduler=False, clock=now).state.runtime
    runtime.text_ai.config.provider = "openai"
    token = runtime.store.create_owner_session()
    for who in (None, {"kind":"agent","session":token}, {"kind":"owner","session":"invalid"}):
        with runtime.owner_spend_scope(who):
            assert not runtime.openai_spend.owner_test_request
    who = {"kind":"owner","session":token}
    with runtime.owner_spend_scope(who):
        for _ in range(3):
            runtime.text_ai._reserve_usage("conversation", reservation=("session_input", VOICE, 65))
    with pytest.raises(DomainError, match="TEXT_AI_CAP"):
        runtime.text_ai._reserve_usage("conversation")
    runtime.store.logout(token)
    with runtime.owner_spend_scope(who):
        assert not runtime.openai_spend.owner_test_request


def test_ordinary_composer_and_stream_admit_manual_tests_beyond_the_caps(tmp_path, monkeypatch):
    from test_home_continuity import normal_desk

    runtime, model, client = normal_desk(tmp_path / "desk")
    path = tmp_path / "private" / "spend.sqlite3"
    now = datetime(2026, 12, 3, 22, tzinfo=HONG_KONG)
    provision(path, start="2026-12-03", through="2026-12-31", share=USD, opening=USD)
    book = runtime.openai_spend = DailySpend(path, lambda: now, owner_testing=True)
    monkeypatch.setenv("DESK_TEXT_DAILY_CAP", "1")
    model.final = "The sky is blue."
    for endpoint in ("messages", "messages/stream"):
        reply = client.post("/api/assistant/" + endpoint,
                            headers={"X-Operation-Id": endpoint.replace("/", "-")},
                            json={"message": "Describe the sky briefly.", "language": "en"})
        reply.raise_for_status()
        assert model.final in reply.text
    with book._db() as db:
        assert db.execute("SELECT COUNT(*) FROM owner_test_attempts").fetchone()[0] == 2
