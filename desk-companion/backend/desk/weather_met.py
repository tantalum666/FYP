"""Local-date readback from MET Norway's worldwide Locationforecast model."""

from collections import defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .weather_forecast import fresh_timestamp, number

MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/complete"


def condition(symbol, language):
    sky = symbol.partition("_")[0]
    for label, english, chinese in (
        ("thunder", "thunderstorms", "雷暴"),
        ("snow", "snow", "雪"),
        ("sleet", "sleet", "雨夹雪"),
        ("rainshowers", "rain showers", "阵雨"),
        ("rain", "rain", "雨"),
        ("partlycloudy", "partly cloudy", "多云"),
        ("cloudy", "overcast", "阴天"),
        ("clearsky", "clear", "晴"),
        ("fair", "mostly clear", "大致晴朗"),
        ("fog", "fog", "雾"),
    ):
        if label in sky:
            return chinese if language == "zh" else english
    return ""


def met_forecast(read, place, language, now):
    raw = read(
        MET_URL, {"lat": round(place.latitude, 4), "lon": round(place.longitude, 4)}, ttl=3600
    )
    properties = raw["properties"]
    meta = properties["meta"]
    issued = fresh_timestamp(meta["updated_at"], now, 12 * 3600)
    units = meta["units"]
    if units.get("air_temperature") != "celsius":
        raise ValueError("Unknown forecast temperature unit")
    zone = ZoneInfo(place.timezone)
    grouped = defaultdict(list)
    current = None
    previous = None
    for sample in properties["timeseries"]:
        stamp = datetime.fromisoformat(sample["time"])
        if stamp.tzinfo is None or (previous and stamp <= previous):
            raise ValueError("Unordered or undated forecast sample")
        previous = stamp
        local = stamp.astimezone(zone)
        data = sample["data"]
        temp = number(data["instant"]["details"]["air_temperature"], -100, 70)
        block = data.get("next_1_hours") or data.get("next_6_hours") or {}
        sky = condition(block.get("summary", {}).get("symbol_code", ""), language)
        if timedelta() <= now - stamp <= timedelta(hours=2):
            current = {
                "time": local.isoformat(),
                "temperature_c": temp,
                "conditions": sky,
                "basis": "model",
            }
        # Only attribute precipitation to a date when the whole interval lies on that date.
        hours = 1 if data.get("next_1_hours") else 6
        end = (stamp + timedelta(hours=hours, microseconds=-1)).astimezone(zone)
        amount = block.get("details", {}).get("precipitation_amount")
        wet = None
        if (
            end.date() == local.date()
            and units.get("precipitation_amount") == "mm"
            and amount is not None
        ):
            wet = number(amount, 0, 3000) > 0
        grouped[local.date()].append((local.hour, temp, sky, wet))

    days = []
    for day, samples in grouped.items():
        temperatures = [item[1] for item in samples]
        conditions = sorted(
            (item for item in samples if item[2]), key=lambda item: abs(item[0] - 12)
        )
        row = {
            "date": day.isoformat(),
            "sampled_range": True,
            "minimum_c": min(temperatures),
            "maximum_c": max(temperatures),
        }
        if conditions:
            row["conditions"] = conditions[0][2]
        wet_periods = [item[3] for item in samples if item[3] is not None]
        if wet_periods:
            row["period_precipitation"] = any(wet_periods)
        days.append(row)
    if not days:
        raise ValueError("No forecast samples")
    result = {
        "source": "MET Norway",
        "source_url": "https://api.met.no/weatherapi/locationforecast/2.0/documentation",
        "timezone": zone.key,
        "issued_at": issued.isoformat(),
        "days": days,
    }
    if current:
        result["current"] = current
    return result
