"""Trusted city/airport combinations. Coordinates come from the local gazetteer."""

from dataclasses import dataclass
from functools import lru_cache
from math import asin, cos, radians, sin, sqrt

from ..flight_booking.timetable import known_airport
from ..weather_city_index import city_matches, name_key, simplified


@dataclass(frozen=True)
class City:
    name: str
    zh: str
    country: str
    airports: tuple[str, ...]
    aliases: tuple[str, ...] = ()

    def label(self, zh):
        return self.zh if zh else self.name


# Conservative airport-to-centre planning allowances. These are estimates,
# independent of airline schedules and not live ground-transport quotes.
TRANSIT_MINUTES = {
    "HND": 50,
    "NRT": 90,
    "KIX": 75,
    "ICN": 80,
    "GMP": 50,
    "PVG": 75,
    "SHA": 45,
    "TPE": 65,
    "TSA": 40,
    "LGW": 85,
    "LHR": 65,
}


CITIES = (
    City("Tokyo", "东京", "JP", ("HND", "NRT"), ("tyo", "东京市")),
    City("Osaka", "大阪", "JP", ("KIX",)),
    City("Kyoto", "京都", "JP", ("KIX",)),
    City("Fukuoka", "福冈", "JP", ("FUK",)),
    City("Sapporo", "札幌", "JP", ("CTS",)),
    City("Nagoya", "名古屋", "JP", ("NGO",)),
    City("Naha", "那霸", "JP", ("OKA",), ("冲绳", "okinawa")),
    City("Hong Kong", "香港", "HK", ("HKG",), ("hongkong",)),
    City("Taipei", "台北", "TW", ("TPE", "TSA")),
    City("Seoul", "首尔", "KR", ("ICN", "GMP"), ("sel",)),
    City("Busan", "釜山", "KR", ("PUS",)),
    City("Singapore", "新加坡", "SG", ("SIN",)),
    City("Bangkok", "曼谷", "TH", ("BKK", "DMK")),
    City("Phuket", "普吉", "TH", ("HKT",), ("普吉岛",)),
    City("Kuala Lumpur", "吉隆坡", "MY", ("KUL",)),
    City("Shanghai", "上海", "CN", ("PVG", "SHA")),
    City("Beijing", "北京", "CN", ("PEK", "PKX")),
    City("Guangzhou", "广州", "CN", ("CAN",)),
    City("Shenzhen", "深圳", "CN", ("SZX",)),
    City("Chengdu", "成都", "CN", ("TFU", "CTU")),
    City("Hangzhou", "杭州", "CN", ("HGH",)),
    City("Sydney", "悉尼", "AU", ("SYD",), ("雪梨",)),
    City("Melbourne", "墨尔本", "AU", ("MEL",)),
    City("Vancouver", "温哥华", "CA", ("YVR",)),
    City("Toronto", "多伦多", "CA", ("YYZ",)),
    City("London", "伦敦", "GB", ("LHR", "LGW")),
    City("Paris", "巴黎", "FR", ("CDG", "ORY")),
    City("New York", "纽约", "US", ("JFK", "EWR"), ("nyc",)),
    City("Los Angeles", "洛杉矶", "US", ("LAX",)),
    City("San Francisco", "旧金山", "US", ("SFO",), ("三藩市",)),
    City("Dubai", "迪拜", "AE", ("DXB",)),
)
NAMES = {name_key(n): city for city in CITIES for n in (city.name, city.zh, *city.aliases)}
NATIONS = {
    "日本": "JP",
    "韩国": "KR",
    "中国": "CN",
    "泰国": "TH",
    "英国": "GB",
    "澳大利亚": "AU",
    "澳洲": "AU",
    "美国": "US",
    "加拿大": "CA",
    "法国": "FR",
}
AIRPORTS = {a: c for c in reversed(CITIES) for a in c.airports}
AIRPORT_NAMES = {
    "羽田": "HND",
    "成田": "NRT",
    "haneda": "HND",
    "narita": "NRT",
    "浦东": "PVG",
    "虹桥": "SHA",
    "仁川": "ICN",
    "金浦": "GMP",
}


def locate(value):
    text = name_key(simplified(value or "")).removesuffix("机场").strip()
    code = AIRPORT_NAMES.get(text, text.upper())
    if code in AIRPORTS:
        return AIRPORTS[code], (code,)
    city = NAMES.get(text) or NAMES.get(text.removesuffix("市"))
    if not city:
        for prefix, country in NATIONS.items():
            other = NAMES.get(text.removeprefix(prefix).strip())
            if other and other.country == country:
                city = other
                break
    if not city:
        return None, ()
    return city, tuple(code for code in city.airports if known_airport(code))


@lru_cache(maxsize=48)
def centre(city):
    try:
        point = next(
            (p for p in city_matches(city.name) if p["country_code"] == city.country), None
        )
        if point:
            return point["latitude"], point["longitude"]
    except (KeyError, OSError, ValueError):
        pass
    return None


def kilometres(point, lat, lon):
    if not point or type(lat) not in (float, int) or type(lon) not in (float, int):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat, lon) == (0, 0):
        return None
    a, b, c, d = map(radians, (*point, lat, lon))
    delta = sin((c - a) / 2) ** 2 + cos(a) * cos(c) * sin((d - b) / 2) ** 2
    return round(12742 * asin(min(1, sqrt(delta))), 1)


def district_centre(city, name):
    """Do not use a similarly named place elsewhere in the country."""
    reference = centre(city)
    if not name or not reference:
        return None
    try:
        points = [
            (row["latitude"], row["longitude"])
            for row in city_matches(name)
            if row["country_code"] == city.country
            and (distance := kilometres(reference, row["latitude"], row["longitude"])) is not None
            and distance < 40
        ]
    except (KeyError, OSError, ValueError):
        return None
    return points[0] if len(points) == 1 else None
