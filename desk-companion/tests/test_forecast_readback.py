from datetime import timedelta

import httpx
import pytest

from desk.app import create_app
from desk.weather import WeatherQuery, WeatherService
from desk.weather_conversation import direct_query
from desk.weather_met import MET_URL
from session_protocol_fixture import install_session_protocol
from test_global_weather import NOW, fixture_weather, login, send


@pytest.mark.parametrize(
    ("text", "place", "count"),
    [
        ("帮我看一下北京的天气，未来七天", "北京", 7),
        ("請查一下奧斯陸未來五天的天氣", "奥斯陆", 5),
        ("未来一周墨尔本的天气", "墨尔本", 7),
        ("香港的天氣預報，接下來兩天", "香港", 2),
        ("Weather in Lima, for the next seven days?", "Lima", 7),
    ],
)
def test_public_place_and_range_are_independent(text, place, count):
    args = direct_query(text)
    assert (args["location"], args["days"], args["period"]) == (place, count, "forecast")


@pytest.mark.parametrize(
    "text",
    [
        "北京的天气，未来十七天",
        "邮箱里目的地未来七天的天气",
        "悉尼和东京未来一周的天气",
        "北京的天气，未来七天，然后帮我发邮件",
        "weather in Paris for the next 21 days",
    ],
)
def test_unresolved_or_compound_requests_keep_sessions(text):
    assert direct_query(text) is None


def test_secondary_forecast_keeps_local_dates_units_and_source_receipt(tmp_path):
    app = create_app(tmp_path, password="fixture", scheduler=False)
    calls = []

    def fetch(url, params):
        calls.append(url)
        if "/search" in url:
            return fixture_weather(url, params)
        if url != MET_URL:
            raise httpx.ConnectTimeout("unavailable")
        assert params == {"lat": 35.69, "lon": 139.69}
        return {
            "properties": {
                "meta": {
                    "updated_at": NOW.isoformat(),
                    "units": {"air_temperature": "celsius", "precipitation_amount": "mm"},
                },
                "timeseries": [
                    {
                        "time": (NOW + timedelta(hours=6 * i)).isoformat(),
                        "data": {
                            "instant": {"details": {"air_temperature": 6 if i % 2 else 13}},
                            "next_6_hours": {
                                "summary": {"symbol_code": "cloudy"},
                                "details": {"precipitation_amount": float(i == 1)},
                            },
                        },
                    }
                    for i in range(28)
                ],
            }
        }

    runtime = app.state.runtime
    runtime.data.weather_provider = WeatherService(fetch, now=lambda: NOW)
    api = install_session_protocol(runtime)
    client = login(app)
    reply, events = send(client, "seven-day-chat", "帮我看一下东京的天气，未来七天", stream=True)
    assert not api.creations and calls.count(MET_URL) == 1
    assert [e["phase"] for e in events if e.get("tool") == "weather_query"] == [
        "started",
        "finished",
    ]
    assert all(
        text in reply["message"]
        for text in ("MET Norway", "2026-11-23", "2026-11-29", "13°C", "预计有降水", "未预报降水")
    )
    assert "%" not in reply["message"] and "2026-11-22" not in reply["message"]
    second = runtime.data.weather_provider.query(
        WeatherQuery(location="东京", language="zh", days=7)
    )
    assert len(second["days"]) == 7 and calls.count(MET_URL) == 1


def test_interrupted_mixed_question_keeps_completed_public_read(tmp_path):
    app = create_app(tmp_path, password="fixture", scheduler=False)
    runtime = app.state.runtime
    runtime.data.weather_provider = WeatherService(fixture_weather, now=lambda: NOW)
    api = install_session_protocol(runtime)
    api.next_calls = [("weather_query", {"location": "Tokyo", "language": "en", "period": "today"})]
    api.drop_after_result = True
    reply, _ = send(
        login(app),
        "partial-public-weather",
        "I am planning a trip. Check Tokyo's weather and explain how the weather model works.",
        stream=True,
    )
    assert api.functions and "Weather retrieved this turn" in reply["message"]
    assert "73%" in reply["message"] and reply["kind"] == "clarify"
