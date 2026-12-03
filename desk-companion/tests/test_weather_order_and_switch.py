from itertools import permutations

import httpx
import pytest
from desk.weather import WeatherQuery, WeatherService
from desk.weather_chinese import parse_chinese
from desk.weather_conversation import direct_query
from desk.weather_places import GEOCODING_URL, PlaceProblem, resolve_place
from test_global_weather import NOW, model_data


@pytest.mark.parametrize("joiner", ["", "，", "、"])
def test_place_subject_and_range_can_move_independently(joiner):
    for tokens in permutations(("多伦多", "未来三天", "天气")):
        assert direct_query("帮我看看" + joiner.join(tokens) + "？") == {
            "language": "zh",
            "location": "多伦多",
            "period": "forecast",
            "days": 3,
            "start_date": "today",
        }


def test_followup_changes_only_the_requested_dimension():
    first = direct_query("查一下圣保罗未来一周的天气")
    second = direct_query("那紐約呢？", first)
    assert second == {**first, "location": "纽约"}
    assert direct_query("那明天呢？", second) == {
        "location": "纽约",
        "language": "zh",
        "period": "today",
        "start_date": "tomorrow",
        "days": 1,
    }
    assert direct_query("天气呢，法国，巴黎？", first)["country_code"] == "FR"
    assert direct_query("换成新西兰的惠灵顿呢？", first) == {
        **first,
        "location": "惠灵顿",
        "country_code": "NZ",
    }
    assert direct_query("法国巴黎后天天气怎么样")["location"] == "巴黎"
    assert parse_chinese("换一个订单", first) is None
    assert direct_query("上海呢") is None
    assert direct_query("天气嘛我想知道的是奥斯陆明天的") is None
    assert direct_query("麻烦查一下天气，再帮我给同事发邮件，北京") is None


def test_offline_geocoding_resolves_real_aliases_and_rejects_unqualified_ambiguity():
    def down(*_args, **_kw):
        raise httpx.ConnectTimeout("offline")

    for city, code, zone in (
        ("紐約", "US", "America/New_York"),
        ("开普敦", "ZA", "Africa/Johannesburg"),
        ("墨西哥城", "MX", "America/Mexico_City"),
        ("法国巴黎", "FR", "Europe/Paris"),
    ):
        place = resolve_place(down, city, None, "zh")
        assert (place.code, place.timezone) == (code, zone)
    with pytest.raises(PlaceProblem) as exc:
        resolve_place(down, "Springfield", None, "en")
    assert exc.value.reason == "ambiguous" and len(exc.value.choices) >= 2
    with pytest.raises(httpx.ConnectTimeout):
        resolve_place(down, "Unlisted-Locality-Test", None, "en")


def test_hong_kong_future_days_can_recover_without_substituting_a_station():
    def upstream(url, params):
        if "weather.gov.hk" in url:
            raise httpx.ReadTimeout("unavailable")
        assert url != GEOCODING_URL
        return model_data(params)

    data = WeatherService(upstream, now=lambda: NOW).query(
        WeatherQuery(
            location="香港", language="zh", period="forecast", start_date="tomorrow", days=3
        )
    )
    assert data["available"] and data["source"] == "Open-Meteo"
    assert len(data["days"]) == 3 and "实测" not in data["summary"]


def test_city_change_after_official_function_uses_only_the_last_same_chat(tmp_path):
    from desk.app import create_app
    from session_protocol_fixture import install_session_protocol
    from test_global_weather import login, fixture_weather

    app = create_app(tmp_path, password="fixture", scheduler=False)
    runtime = app.state.runtime
    provider = install_session_protocol(runtime)
    provider.next_calls = [
        ("weather_query", {"location": "Tokyo", "period": "forecast", "days": 3, "language": "zh"})
    ]
    runtime.data.weather_provider = WeatherService(fixture_weather, now=lambda: NOW)
    client = login(app)

    def turn(message, key, chat=None):
        response = client.post(
            "/api/assistant/messages",
            json={
                "message": message,
                "language": "zh",
                **({"conversation_id": chat} if chat else {}),
            },
            headers={"X-Desk-Request": "1", "X-Operation-Id": key},
        )
        response.raise_for_status()
        return response.json()

    first = turn("我这几天要在东京户外工作，帮我看看带伞合不合适，再说说原因。", "semantic-first")
    assert provider.functions and len(provider.creations) == 1
    recorded = []
    old = runtime.data.weather_provider.query

    def capture(query):
        recorded.append(query)
        return old(query)

    runtime.data.weather_provider.query = capture
    second = turn("那換成紐約呢？", "city-change", first["conversation_id"])
    assert (
        second["mode"] == "local_rules"
        and recorded[-1].location == "纽约"
        and recorded[-1].days == 3
    )
    provider.next_calls = []
    other = turn("那明天呢？", "different-chat")
    assert other["mode"] == "ai" and len(recorded) == 1


@pytest.mark.parametrize(
    ("requested", "wrong", "country", "zone", "latitude", "longitude"),
    [
        ("里斯本", "里斯本上城", "PT", "Europe/Lisbon", 38.73, -9.15),
        ("墨尔本", "墨尔本郊区", "AU", "Australia/Melbourne", -37.81, 144.96),
    ],
)
def test_exact_multilingual_city_beats_a_fuzzy_neighborhood_with_http_success(
    requested, wrong, country, zone, latitude, longitude
):
    def fuzzy(_url, _params, **_kwargs):
        return {
            "results": [
                {
                    "id": -42,
                    "name": wrong,
                    "country_code": country,
                    "feature_code": "PPL",
                    "population": 9658,
                    "latitude": 10,
                    "longitude": 10,
                    "timezone": zone,
                }
            ]
        }

    p = resolve_place(fuzzy, requested, country, "zh")
    assert p.name == requested and (p.latitude, p.longitude) == pytest.approx(
        (latitude, longitude), abs=0.03
    )


def test_only_a_fuzzy_match_must_not_generate_a_forecast_for_the_wrong_place():
    calls = []

    def fuzzy(url, _params):
        calls.append(url)
        return {
            "results": [
                {
                    "id": -12,
                    "name": "Expectedville Heights",
                    "country_code": "US",
                    "feature_code": "PPL",
                    "population": 1200,
                    "latitude": 42,
                    "longitude": -84,
                    "timezone": "America/Detroit",
                }
            ]
        }

    r = WeatherService(fuzzy, now=lambda: NOW).query(
        WeatherQuery(location="Expectedville", language="en")
    )
    assert not r["available"] and r["status"] == "confirm_place" and "Heights" in r["summary"]
    assert calls == [GEOCODING_URL]
