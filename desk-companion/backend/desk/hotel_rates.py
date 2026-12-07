"""Owner-scoped hotel rate search through Nuitée Connect."""

import json
import hashlib
import os
import re
from datetime import date
from pathlib import Path
from time import monotonic
from typing import Literal

import httpx
from pydantic import Field, model_validator

from .commerce_review import language_for
from .flight_booking.market_search import real_fare_requested
from .flight_booking.live_fares import minor_amount
from .flight_booking.nuitee_sandbox import API, credentials
from .recall import zone_of
from .schemas import StrictModel
from .store import DomainError
from .turn_activity import note_tool


class HotelRateQuery(StrictModel):
    city: str = Field(min_length=1, max_length=80, description="Canonical city name in English.")
    country: str = Field(pattern=r"^[A-Z]{2}$", description="ISO country code of the hotel destination.")
    checkin: date
    checkout: date
    adults: int = Field(ge=1, le=8, strict=True, description="Number of adults sharing one room.")
    nationality: str = Field(pattern=r"^[A-Z]{2}$", description="ISO nationality code supplied by the traveller.")
    hotel_name: str | None = Field(
        default=None, min_length=1, max_length=120,
        description="Named hotel in English, only when the traveller asks for a specific property.",
    )
    environment: Literal["sandbox", "production"] | None = Field(
        default=None,
        description=(
            "Use sandbox for a test or a rehearsal, including a stay the traveller already "
            "started as a test. Use production only when the traveller asks for actual prices. "
            "Leave null when the conversation establishes no environment."
        ),
    )

    @model_validator(mode="after")
    def stay(self):
        if not 1 <= (self.checkout - self.checkin).days <= 30:
            raise ValueError("Choose a stay of one to thirty nights")
        for name in (self.city, self.hotel_name):
            if name is not None and (not name.strip() or not re.fullmatch(r"[^<>/\\\r\n]+", name)):
                raise ValueError("Enter a city or hotel name")
        return self


TOOL = {
    "name": "hotel_rate_search",
    "description": (
        "Look up Nuitée hotel prices in HKD for a one-room stay. Use a city, country, both dates, "
        "adult count and the traveller's stated nationality. Ask for missing details. "
        "Read the owner's intent and the stay's conversation to identify the requested environment. "
        "This function only quotes and cannot reserve rooms or process a payment."
    ),
    "parameters": HotelRateQuery.model_json_schema(),
}


_HOTEL_TOPIC = re.compile(r"酒店|旅[馆館]|房[价價]|[订訂]房|\bhotels?\b", re.I)
_STAY_DETAILS = re.compile(
    r"入住|退房|房[间間]|住宿|国籍|國籍|\b(?:check[- ]?(?:in|out)|stay|room|nationality)\b",
    re.I,
)
_STAY_FOLLOW_UP = re.compile(
    r"\d{1,2}\s*(?:月|号|號|日)|[一二三四五六七八九十]+\s*(?:月|号|號)|"
    r"(?:\d+|[一两兩二三四])\s*(?:位|个|個|名)(?:成人|人|入住)|\b(?:nights?|guests?)\b",
    re.I,
)
_WEBSITE_REQUEST = re.compile(
    r"(?:打开|打開|访问|訪問|浏览|瀏覽|进入|進入|用|在|到|去|查)[^，。；！？\n]{0,16}(?:官网|官網|网站|網站|网页|網頁|浏览器|瀏覽器|https?://)"
    r"|(?:官网|官網|网页|網頁)(?:上)?(?:查|看)|\b(?:open|visit|browse|use|check|on)\b.{0,40}"
    r"(?:\b(?:website|official site|browser)\b|https?://)",
    re.I,
)
_AVOID_WEBSITE = re.compile(
    r"(?:不用|不要|别|別|唔好)[^，。；！？\n]{0,16}(?:官网|官網|网站|網站|网页|網頁|浏览器|瀏覽器)"
    r"|\b(?:don.t|do not|avoid)\b.{0,25}\b(?:browser|website|official site)\b",
    re.I,
)
BROWSER_TOOLS = frozenset({"browser_research_draft", "read_public_page"})
USE_CONNECT = {
    "error": "HOTEL_USE_NUITEE",
    "message": "Use hotel_rate_search for this stay, or ask for the missing stay details. "
               "Use a website when the owner asks to use that website.",
    "saved": False,
}
_TEST_CONTINUATION = re.compile(
    r"(?:(?:那(?:就|么|麼)?|我[们們]|先|就|[请請]|[帮幫]我|好的?)[\s,，]*)*"
    r"(?:[走跑做来來试試](?:一遍|一轮|一輪|一下|一次|个|個)?)?"
    r"(?:测试|測試|沙[盒箱]|演示|模拟|模擬)(?:模式|流程|一遍|一下|吧)?"
    r"|(?:switch to |use |let['’]s (?:do|run) (?:a )?)?(?:the )?(?:sandbox|test)(?: mode| run)?",
    re.I,
)
_BARE_HOTEL_TEST = re.compile(
    r"(?:(?:[请請]|[帮幫]我)\s*)*(?:[查订訂]|[预預][订訂]|查[询詢])?\s*(?:测试|測試|沙[盒箱])酒店"
    r"|(?:(?:book|find|search for) (?:a )?)?(?:test|sandbox) hotels?",
    re.I,
)


def _test_continuation(words):
    return bool(_TEST_CONTINUATION.fullmatch(words.strip(" .,，。!！?？")))


def prefers_connect(words, recent_turns=()):
    if _WEBSITE_REQUEST.search(words) and not _AVOID_WEBSITE.search(words):
        return False
    if _HOTEL_TOPIC.search(words):
        return True
    if not (_STAY_DETAILS.search(words) or _STAY_FOLLOW_UP.search(words)):
        return False
    for turn in recent_turns:
        prior = turn.get("text", turn.get("body", ""))
        if turn.get("role") != "user":
            continue
        if _WEBSITE_REQUEST.search(prior) and not _AVOID_WEBSITE.search(prior):
            return False
        if _HOTEL_TOPIC.search(prior):
            return True
        if not (_STAY_DETAILS.search(prior) or _STAY_FOLLOW_UP.search(prior)):
            break
    return False


def follow_up(runtime, payload, principal, chat):
    if (
        not chat or not principal or principal.get("kind") != "owner"
        or payload.selected_commerce_card or payload.flight_review or payload.shopping_review
        or payload.attachment_ids or chat.attachment_ids
    ):
        return None
    bare_request = _BARE_HOTEL_TEST.fullmatch(payload.message.strip(" .,，。!！?？"))
    previous = chat.preceding_hotel()
    if not bare_request and not (previous and _test_continuation(payload.message)):
        return None
    if not previous and (chat.items or (
        chat.home_generation is not None and payload.continue_home and payload.task_id is None
        and runtime.home_history.provider_turns(principal, "text")
    )):
        # A request to test may refer to details which still need interpretation.
        return None
    runtime.personal_context.require_visible(principal)
    note_tool("local_hotel_request", "ok")
    if previous:
        return {"hotel_rate_query": {**previous, "environment": "sandbox"}, "saved": False}
    zh = language_for(payload.message, payload.language) == "zh"
    return reply(
        "可以在这里走酒店沙盒。你想订哪一家酒店？请告诉我入住和退房日期、成人数和旅客国籍。"
        if zh else "We can use the hotel sandbox here. Which hotel or city, check-in and check-out dates, adult count, and traveller nationality should I use?",
        clarify=True,
    )


def _production_requested(words):
    return real_fare_requested(words) or bool(re.search(
        r"\b(?:real|live|production) hotel", words, re.I,
    ))


def _sample(words):
    return not _production_requested(words) and bool(re.search(
        r"(?:测试|測試|沙[盒箱]|演示|模拟|模擬).{0,14}(?:酒店|房价|房價|预订房|預訂房|订房|訂房)"
        r"|(?:酒店|房价|房價|订房|訂房).{0,8}(?:用测试|仅测试|沙盒)"
        r"|\b(?:sandbox|test|demo)\s+(?:hotels?|hotel rates)\b",
        words,
        re.I,
    ))


def _sandbox_for_turn(words, chat, retained=()):
    if _production_requested(words):
        return False
    if _sample(words):
        return True
    testing = _test_continuation(words)
    previous = chat.preceding_hotel() if chat else None
    if previous:
        if testing:
            return True
        if previous.get("environment"):
            return previous["environment"] == "sandbox"
    # A property name, dates or guests can arrive as separate replies.
    # Use the latest explicit environment in this hotel discussion.
    continuing_stay = False
    for item in reversed(getattr(chat, "items", ()) or retained):
        text = item.get("text", item.get("body", ""))
        if item.get("role") == "assistant":
            continuing_stay = bool(_STAY_DETAILS.search(text) or _HOTEL_TOPIC.search(text))
        elif item.get("role") == "user":
            if _production_requested(text):
                return False
            if _HOTEL_TOPIC.search(text):
                if testing or _sample(text):
                    return True
            elif not continuing_stay:
                break
            testing = testing or _test_continuation(text)
            continuing_stay = False
    return False


def _list(obj, field):
    result = obj.get(field) if isinstance(obj, dict) else None
    return result if isinstance(result, list) else []


def supplier_error(payload):
    error = payload.get("error") if isinstance(payload, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    return code if type(code) is int else None


class HotelRates:
    def __init__(self, *, transport=None):
        self.profiles = {
            True: os.getenv("DESK_NUITEE_SANDBOX_PROFILE"),
            False: os.getenv("DESK_NUITEE_PRODUCTION_PROFILE"),
        }
        self.transport = transport

    def _request(self, client, method, endpoint, **params):
        with client.stream(method, endpoint, **params) as response:
            if response.status_code in {401, 403}:
                raise DomainError("HOTEL_NUITEE_ACCESS_REQUIRED", 403)
            response.raise_for_status()
            body = bytearray()
            for block in response.iter_bytes():
                if len(body) + len(block) > 8_000_000:
                    raise DomainError("HOTEL_RATES_UNAVAILABLE", 502)
                body.extend(block)
        value = json.loads(body)
        if endpoint == "hotels/rates" and supplier_error(value) == 2001:
            return None
        if not isinstance(value, dict) or not isinstance(value.get("data"), list):
            raise DomainError("HOTEL_RATES_UNAVAILABLE", 502)
        return value

    def _client(self, keys):
        return httpx.Client(
            base_url=API + "/", headers={"X-API-Key": keys["private"]},
            trust_env=False, follow_redirects=False, timeout=15, transport=self.transport,
        )

    def search(self, query, *, sandbox):
        profile = self.profiles[sandbox]
        keys = credentials(Path(profile), production=not sandbox) if profile else None
        if not keys:
            raise DomainError(
                "HOTEL_SANDBOX_REQUIRED" if sandbox else "HOTEL_PRODUCTION_KEY_REQUIRED", 409,
            )
        version = hashlib.sha256(keys["private"].encode()).hexdigest()
        try:
            with self._client(keys) as client:
                filters = {
                    "cityName": query.city.strip(), "countryCode": query.country, "limit": 8,
                }
                if query.hotel_name:
                    filters["hotelName"] = query.hotel_name.strip()
                listings = self._request(client, "GET", "data/hotels", params=filters)
                names = {}
                for hotel in listings["data"][:8]:
                    if not isinstance(hotel, dict):
                        continue
                    ident, label = hotel.get("id"), hotel.get("name")
                    if (
                        isinstance(ident, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", ident)
                        and isinstance(label, str) and label.strip()
                        and str(hotel.get("country", "")).upper() == query.country
                    ):
                        names[ident] = " ".join(label.split())[:120]
                stay = query.model_dump(mode="json")
                return version, self._rates(client, names, stay, query.nationality, sandbox)
        except (httpx.HTTPError, ValueError) as error:
            raise DomainError("HOTEL_RATES_UNAVAILABLE", 502) from error

    def refresh_option(self, keys, stay, nationality, option):
        try:
            with self._client(keys) as client:
                rows = self._rates(
                    client, {option["hotel"]: option["name"]}, stay, nationality,
                    sandbox=True, bookable=True,
                )
        except (httpx.HTTPError, ValueError) as error:
            raise DomainError("HOTEL_RATES_UNAVAILABLE", 502) from error
        if not rows:
            raise DomainError("HOTEL_RATE_UNAVAILABLE", 409)
        return rows[0]

    def _rates(self, client, names, stay, nationality, sandbox, *, bookable=False):
        if not names:
            return []
        rates = self._request(client, "POST", "hotels/rates", json={
            "hotelIds": list(names), "currency": "HKD", "guestNationality": nationality,
            "checkin": stay["checkin"], "checkout": stay["checkout"],
            "occupancies": [{"adults": stay["adults"]}], "timeout": 10, "maxRatesPerHotel": 8,
        })
        if rates is None:
            return []
        # The published response marks sandbox results; never present them as live prices.
        marker = rates.get("sandbox")
        if (sandbox and marker is not True) or (not sandbox and marker is not None and marker is not False):
            raise DomainError("HOTEL_ENVIRONMENT_UNVERIFIED", 409)
        prices = {}
        for hotel in rates["data"]:
            ident = hotel.get("hotelId") if isinstance(hotel, dict) else None
            if not isinstance(ident, str) or ident not in names:
                continue
            for room in _list(hotel, "roomTypes"):
                quote = room.get("offerRetailRate") if isinstance(room, dict) else None
                if not isinstance(quote, dict) or quote.get("currency") != "HKD":
                    continue
                amount = quote.get("amount")
                if type(amount) not in (int, float) or not 0 < amount < 5_000_000:
                    continue
                price = minor_amount(amount)
                if not price:
                    continue
                offer = room.get("offerId")
                if not isinstance(offer, str) or not re.fullmatch(r"[A-Za-z0-9_=.\-]{1,24000}", offer):
                    offer = None
                if bookable and not offer:
                    continue
                candidate = {"amount_minor": price, "name": names[ident], "offer": offer, "hotel": ident}
                previous = prices.get(ident)
                if not previous or (price, not offer) < (previous["amount_minor"], not previous["offer"]):
                    prices[ident] = candidate
        return sorted(prices.values(), key=lambda row: (row["amount_minor"], row["name"].casefold()))[:5]


ERRORS = {
    "HOTEL_PRODUCTION_KEY_REQUIRED": (
        "查真实酒店房价需要先接入 Nuitée Connect 的生产密钥。",
        "A Nuitée Connect production key is required for real hotel prices.",
    ),
    "HOTEL_SANDBOX_REQUIRED": ("这台设备还没接入 Nuitée 沙盒。", "The Nuitée sandbox has not been connected on this desk."),
    "HOTEL_NUITEE_ACCESS_REQUIRED": ("Nuitée 拒绝了酒店查询，请核对该环境的权限。", "Nuitée denied the hotel lookup. Check the key and access for that environment."),
    "HOTEL_ENVIRONMENT_UNVERIFIED": ("房价返回的环境无法核实。", "The environment of the returned prices could not be verified."),
    "HOTEL_RATES_UNAVAILABLE": ("Nuitée 暂时没有返回可核对的酒店报价。", "Nuitée did not return verifiable hotel rates this time."),
}


def present(runtime, principal, payload, request, *, chat=None, key=None):
    runtime.personal_context.require_visible(principal)
    query = HotelRateQuery.model_validate(request)
    zh = language_for(payload.message, payload.language) == "zh"
    if query.environment is None:
        # Older Function results lack mode. Reuse the authorized context for these receipts.
        retained = (
            runtime.home_history.provider_turns(principal, "text")
            if chat and not chat.items and chat.home_generation is not None
            and payload.continue_home and payload.task_id is None else ()
        )
        query.environment = "sandbox" if _sandbox_for_turn(payload.message, chat, retained) else "production"
    sandbox = query.environment == "sandbox"
    if query.checkin < runtime.store.clock().astimezone(zone_of(runtime)).date():
        return reply("请提供尚未过去的入住日期。" if zh else "Please give a check-in date that is still ahead.", clarify=True)
    if chat and key:
        chat.hotel_turn = key, query.model_dump(mode="json")
    started = monotonic()
    try:
        version, options = runtime.hotel_rates.search(query, sandbox=sandbox)
    except DomainError as error:
        if error.code not in {"HOTEL_PRODUCTION_KEY_REQUIRED", "HOTEL_SANDBOX_REQUIRED"}:
            note_tool("nuitee_hotel_rates", error.code, duration_ms=round((monotonic() - started) * 1000))
        return reply(ERRORS.get(error.code, ERRORS["HOTEL_RATES_UNAVAILABLE"])[0 if zh else 1], clarify=True)
    runtime.personal_context.require_visible(principal)
    note_tool("nuitee_hotel_rates", "ok", duration_ms=round((monotonic() - started) * 1000))
    label = ("Nuitée 沙盒酒店报价" if sandbox else "Nuitée 酒店查询报价") if zh else (
        "Nuitée sandbox hotel quotes" if sandbox else "Nuitée hotel search quotes"
    )
    if not options:
        if query.hotel_name:
            return reply(
                f"{label}。{query.hotel_name} 在指定日期暂无可核对的报价。"
                if zh else f"{label}. No verifiable rate for {query.hotel_name} on these dates."
            )
        return reply(f"{label}。指定日期内暂无可展示的房价。" if zh else f"{label}. No displayable rates were returned.")
    dates = f"{query.checkin.isoformat()} → {query.checkout.isoformat()}"
    party = f"1 间房 · {query.adults} 位成人" if zh else f"1 room · {query.adults} adult(s)"
    lines = [f"{label} · {query.city.strip()} · {dates} · {party}"]
    lines.extend(f"{option['name']} · HK${option['amount_minor'] / 100:,.2f}" for option in options)
    lines.append("这是查询报价。房型、税费和退改条款以预订核价为准。" if zh else
                 "These are search quotes. Confirm room type, fees and cancellation terms at prebooking.")
    result = reply("\n\n".join(lines))
    if sandbox and chat and key:
        bookable = [row for row in options if row["offer"]]
        if bookable:
            result["hotel_checkout"] = runtime.hotel_checkouts.attach(
                principal, chat, key, query, version, bookable,
            )
    return result


def reply(message, *, clarify=False):
    return {"mode":"local", "kind":"clarify" if clarify else "reply", "message":message, "saved":False}
