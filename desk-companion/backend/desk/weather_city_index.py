"""Exact public city names from GeoNames. The index does not need another network request."""

from functools import lru_cache
import json
import re
from pathlib import Path
import unicodedata
from zipfile import ZipFile

from opencc import OpenCC

DATA = Path(__file__).with_name("data") / "cities15000.zip"


HAN = re.compile(r"[\u3400-\u9fff]")


@lru_cache(maxsize=2)
def _converter(direction):
    return OpenCC(direction)


def simplified(text):
    return _converter("t2s").convert(text) if HAN.search(text) else text


def script_variants(text):
    if not HAN.search(text):
        return [text]
    return list(dict.fromkeys([_converter("s2t").convert(text), simplified(text)]))


def name_key(name):
    return " ".join(unicodedata.normalize("NFKC", name).casefold().split())


@lru_cache(maxsize=1)
def territory_names():
    return json.loads(DATA.with_name("weather-territories.json").read_text())


@lru_cache(maxsize=1)
def territory_codes():
    return {
        name_key(name): code
        for code, data in territory_names().items()
        for name in (code, *data.get("zh", ()), *data.get("en", ()))
    }


@lru_cache(maxsize=1)
def chinese_country_prefixes():
    names = [
        (name, code)
        for name, code in territory_codes().items()
        if len(name) >= 2 and HAN.match(name)
    ]
    return sorted(names, key=lambda entry: len(entry[0]), reverse=True)


def qualified_city(text, code):
    """Use a supplied country as a filter. A standalone country still needs a city."""
    parts = [s.strip() for s in text.split(",")]
    places = territory_codes()
    if len(parts) >= 2 and (named := places.get(name_key(parts[-1]))):
        if code and code != named:
            return text, code
        return ", ".join(parts[:-1]), named
    if len(parts) == 1 and name_key(text) not in places:
        for name, named in chinese_country_prefixes():
            if text.startswith(name) and code in (None, named):
                city = text[len(name) :].removeprefix("的").strip()
                if len(city) >= 2:
                    return city, named
    return text, code


def city_matches(name):
    """Stream the 34k-row gazetteer. Keep exact public matches and discard the search text."""
    keys = {name_key(v) for v in script_variants(name)}
    if len(name.strip()) < 2:
        return ()
    found = []
    with ZipFile(DATA) as archive, archive.open("cities15000.txt") as rows:
        for raw in rows:
            fields = raw.decode().rstrip("\r\n").split("\t")
            primary, ascii_name, alternatives = fields[1:4]
            names = [primary, ascii_name, *alternatives.split(",")]
            if not any(name_key(alias) in keys for alias in names):
                continue
            found.append(
                {
                    "id": int(fields[0]),
                    "name": primary,
                    "latitude": float(fields[4]),
                    "longitude": float(fields[5]),
                    "feature_code": fields[7],
                    "country_code": fields[8],
                    "admin1": fields[10],
                    "population": int(fields[14] or 0),
                    "timezone": fields[17],
                }
            )
    return tuple(sorted(found, key=lambda row: row["population"], reverse=True))
