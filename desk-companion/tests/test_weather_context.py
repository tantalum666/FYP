"""Context carry-over stays bound to one adjacent, read-only exchange."""

import httpx
from desk.app import create_app
from desk.weather import WeatherService
from desk.weather_conversation import direct_query
from session_protocol_fixture import install_session_protocol
from test_global_weather import NOW, fixture_weather, login


def test_short_english_followup_and_new_topic(tmp_path):
    app = create_app(tmp_path, password="fixture", scheduler=False)
    rt = app.state.runtime
    model = install_session_protocol(rt)
    online = [True]
    clock = [0.0]

    def upstream(url, args):
        if not online[0] and "/search" not in url:
            raise httpx.ReadTimeout("controlled outage")
        return fixture_weather(url, args)

    rt.data.weather_provider = WeatherService(upstream, now=lambda: NOW, clock=lambda: clock[0])
    client = login(app)
    chat = None

    def ask(words, key):
        nonlocal chat
        reply = (
            client.post(
                "/api/assistant/messages",
                headers={"X-Operation-Id": key, "X-Desk-Request": "1"},
                json={"message": words, "conversation_id": chat, "language": "en"},
            )
            .raise_for_status()
            .json()
        )
        chat = reply["conversation_id"]
        return reply

    assert "Tokyo" in ask("Weather in Tokyo?", "one")["message"]
    assert "2026-11-24" in ask("And tomorrow?", "two")["message"]
    clock[0] += 99999
    online[0] = False
    failed = ask("Weather in Tokyo?", "lost")
    assert failed["weather_source_failure"]["reason"] == "timeout"
    online[0] = True
    clock[0] += 95
    assert "9.5°C" in ask("再试一下", "retry")["message"]
    assert not model.creations
    assert ask("Change the subject", "new")["message"] == model.final
    assert ask("And tomorrow?", "unrelated")["message"] == model.final
    assert len(model.creations) + len(model.followups) == 2


def test_only_a_failed_weather_utterance_permits_generic_retry():
    query = {"location": "Tokyo", "country_code": "JP", "language": "en", "period": "today"}
    assert direct_query("Try again", query) is None
    assert direct_query("Try again and order this", dict(query, _retry_weather=True)) is None
    assert direct_query("重试", dict(query, _retry_weather=True)) == query
    assert direct_query("What about tomorrow?", query) == dict(query, start_date="tomorrow", days=1)
    assert direct_query("How about tomorrow?") is None
