"""Live hotel comparison and seller-side handoff. Never reserve through an advertisement."""

import re
from urllib.parse import urlencode

from ..store import DomainError
from ..trip_planning.places import centre, kilometres, locate
from ..weather_city_index import city_matches
from .public import clean_text, full_query_url, minor
from .request import SITES

_BASE = {
    "booking": "https://www.booking.com/searchresults.html",
    "agoda": "https://www.agoda.com/search",
    "trip": "https://www.trip.com/hotels/list",
    "expedia": "https://www.expedia.com/Hotel-Search",
    "hotels": "https://www.hotels.com/Hotel-Search",
}


def link(source, query):
    """Keep the search terms visible even if the destination asks to confirm them."""
    if source not in _BASE:
        return None
    name = query.hotel or query.city
    if query.hotel and query.city.casefold() not in name.casefold():
        name += ", " + query.city
    start = query.checkin.isoformat()
    end = query.checkout.isoformat()
    adults = query.adults
    rooms = query.rooms
    if source == "booking":
        params = dict(
            ss=name,
            checkin=start,
            checkout=end,
            group_adults=adults,
            no_rooms=rooms,
            group_children=0,
            selected_currency="HKD",
        )
    elif source == "agoda":
        params = dict(
            textToSearch=name,
            checkIn=start,
            checkOut=end,
            adults=adults,
            rooms=rooms,
            children=0,
            currencyCode="HKD",
        )
    elif source == "trip":
        params = dict(
            keyword=name, checkin=start, checkout=end, adult=adults, room=rooms, curr="HKD"
        )
    else:
        params = dict(destination=name, startDate=start, endDate=end, adults=adults, rooms=rooms)
    return _BASE[source] + "?" + urlencode(params)


def position(city):
    place, _ = locate(city)
    if place:
        return centre(place)
    matches = city_matches(city)
    if len(matches) != 1:
        return None
    return matches[0]["latitude"], matches[0]["longitude"]


def price(text):
    if not isinstance(text, str):
        return None
    match = re.fullmatch(
        r"(?:HK\$|\$|HKD)\s*(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?", text.strip()
    )
    if match:
        return minor(match[1].replace(",", "") + "." + (match[2] or "00"))
    return None


def offer(item, deal, source, query):
    seller = clean_text(deal.get("advertiser"), 56)
    if not seller or (source != "trivago" and seller.casefold() != SITES[source][0].casefold()):
        return None
    total = price(deal.get("price_per_stay"))
    if not total or deal.get("currency") != "HKD":
        return None
    target = full_query_url(
        deal.get("deal_url"),
        "www.trivago.hk",
        {"cip", "currencyCode", "search", "cds", "cdsOrigin"},
    )
    if not target:
        return None
    url, args = target
    if (
        not re.fullmatch(r"/(?:en-HK|zh-Hant-HK|zh-Hans-CN)/lm/[^/]+", url.path)
        or args["currencyCode"] != "HKD"
        or args["cdsOrigin"] != "DEAL_ON_DEALFINDER"
        or not re.fullmatch("[0-9]+", args["cip"])
        or not re.fullmatch(r"[A-Za-z0-9_+/\-=]{6,2800}", args["cds"])
    ):
        return None
    day = f"dr-{query.checkin:%Y%m%d}-{query.checkout:%Y%m%d}"
    rooms = f"rc-{query.rooms}-{query.adults}"
    parts = args["search"].split(";")
    if (
        len(parts) != 4
        or parts[0] != item["accommodation_id"]
        or parts[1] != day
        or not re.fullmatch(r"drs-\d+", parts[2])
        or parts[3] != rooms
    ):
        return None
    flags = deal.get("price_attributes")
    terms = (
        [
            f["id"]
            for f in flags
            if isinstance(f, dict)
            and f.get("id")
            in ("roomOnly", "breakfastIncluded", "freeCancellation", "payAtProperty")
        ]
        if isinstance(flags, list)
        else []
    )
    return dict(
        title=clean_text(item.get("accommodation_name")),
        seller=seller,
        platform="trivago",
        total_minor=total,
        currency="HKD",
        url=url.geturl(),
        terms=terms,
        place=clean_text(item.get("country_city")),
        night_minor=price(deal.get("price_per_night")),
    )


def offers(api, source, query, lang):
    point = position(query.city)
    args = dict(
        arrival=query.checkin.isoformat(),
        departure=query.checkout.isoformat(),
        adults=query.adults,
        rooms=query.rooms,
        country="HK",
        currency="HKD",
        language="ZH_HANT_HK" if lang == "zh" and not query.hotel else "EN_HK",
    )
    if query.hotel:
        args["query"] = query.hotel
        if query.city.casefold() not in query.hotel.casefold():
            args["query"] += ", " + query.city
        tool = "trivago-accommodation-search"
    elif point:
        args.update(latitude=point[0], longitude=point[1])
        tool = "trivago-accommodation-radius-search"
    else:
        return []
    result = api.read(tool, args)
    items = result.get("accommodations")
    if not isinstance(items, list):
        raise DomainError("SITE_UNAVAILABLE", 502)
    seen = {}
    for item in items[:40]:
        if not isinstance(item, dict):
            continue
        title = clean_text(item.get("accommodation_name"))
        ident = clean_text(item.get("accommodation_id"), 32)
        if (
            not title
            or not re.fullmatch(r"\d+-\d+", ident)
            or item.get("arrival") != args["arrival"]
            or item.get("departure") != args["departure"]
            or not isinstance(item.get("deals"), list)
        ):
            continue
        if point:
            distance = kilometres(point, item.get("latitude"), item.get("longitude"))
            if distance is None or distance > 50:
                continue
        elif query.city.casefold() not in clean_text(item.get("country_city")).casefold():
            continue
        if query.hotel:
            names = {
                v
                for v in re.findall(r"\w+", query.hotel.casefold())
                if v not in ("hotel", "the", "by")
            }
            if not names or not names.issubset(set(re.findall(r"\w+", title.casefold()))):
                continue
        for deal in item["deals"][:12]:
            if isinstance(deal, dict) and (row := offer(item, deal, source, query)):
                seen.setdefault(row["url"], row)
    return sorted(seen.values(), key=lambda x: x["total_minor"])[:8]
