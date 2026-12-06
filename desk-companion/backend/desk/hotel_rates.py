"""Owner-scoped hotel rate search through Nuitée Connect."""

import json
import hashlib
import os
import re
from datetime import date
from pathlib import Path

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

    @model_validator(mode="after")
    def stay(self):
        if not 1 <= (self.checkout - self.checkin).days <= 30:
            raise ValueError("Choose a stay of one to thirty nights")
        if not self.city.strip() or not re.fullmatch(r"[^<>/\\\r\n]{1,80}", self.city):
            raise ValueError("Enter a city name")
        return self


TOOL = {
    "name": "hotel_rate_search",
    "description": (
        "Look up Nuitée hotel prices in HKD for a one-room stay. Use a city, country, both dates, "
        "adult count and the traveller's stated nationality. Ask for missing details. "
        "The desk chooses test inventory only when the owner explicitly asks for a test. "
        "This function only quotes and cannot reserve rooms or process a payment."
    ),
    "parameters": HotelRateQuery.model_json_schema(),
}


def _sample(words):
    return not real_fare_requested(words) and bool(re.search(
        r"(?:测试|測試|沙[盒箱]|演示|模拟|模擬).{0,14}(?:酒店|房价|房價|预订房|預訂房|订房|訂房)"
        r"|(?:酒店|房价|房價|订房|訂房).{0,8}(?:用测试|仅测试|沙盒)"
        r"|\b(?:sandbox|test|demo)\s+(?:hotels?|hotel rates)\b",
        words,
        re.I,
    ))


def _list(obj, field):
    result = obj.get(field) if isinstance(obj, dict) else None
    return result if isinstance(result, list) else []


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
        if not isinstance(value, dict) or not isinstance(value.get("data"), list):
            raise DomainError("HOTEL_RATES_UNAVAILABLE", 502)
        return value

    def search(self, query, *, sandbox):
        profile = self.profiles[sandbox]
        keys = credentials(Path(profile), production=not sandbox) if profile else None
        if not keys:
            raise DomainError(
                "HOTEL_SANDBOX_REQUIRED" if sandbox else "HOTEL_PRODUCTION_KEY_REQUIRED", 409,
            )
        version = hashlib.sha256(keys["private"].encode()).hexdigest()
        try:
            with httpx.Client(
                base_url=API + "/", headers={"X-API-Key": keys["private"]},
                trust_env=False, follow_redirects=False, timeout=15, transport=self.transport,
            ) as client:
                listings = self._request(client, "GET", "data/hotels", params={
                    "cityName": query.city.strip(), "countryCode": query.country, "limit": 8,
                })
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
                if not names:
                    return version, []
                rates = self._request(client, "POST", "hotels/rates", json={
                    "hotelIds": list(names), "currency": "HKD", "guestNationality": query.nationality,
                    "checkin": query.checkin.isoformat(), "checkout": query.checkout.isoformat(),
                    "occupancies": [{"adults": query.adults}], "timeout": 10, "maxRatesPerHotel": 8,
                })
        except (httpx.HTTPError, ValueError) as error:
            raise DomainError("HOTEL_RATES_UNAVAILABLE", 502) from error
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
                candidate = {"amount_minor": price, "name": names[ident], "offer": offer, "hotel": ident}
                previous = prices.get(ident)
                if not previous or (price, not offer) < (previous["amount_minor"], not previous["offer"]):
                    prices[ident] = candidate
        return version, sorted(prices.values(), key=lambda row: (row["amount_minor"], row["name"]))[:5]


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
    sandbox = _sample(payload.message)
    if query.checkin < runtime.store.clock().astimezone(zone_of(runtime)).date():
        return reply("请提供尚未过去的入住日期。" if zh else "Please give a check-in date that is still ahead.", clarify=True)
    try:
        version, options = runtime.hotel_rates.search(query, sandbox=sandbox)
    except DomainError as error:
        note_tool("hotel_rate_search", error.code)
        return reply(ERRORS.get(error.code, ERRORS["HOTEL_RATES_UNAVAILABLE"])[0 if zh else 1], clarify=True)
    runtime.personal_context.require_visible(principal)
    note_tool("hotel_rate_search", "ok")
    label = ("Nuitée 沙盒酒店报价" if sandbox else "Nuitée 酒店查询报价") if zh else (
        "Nuitée sandbox hotel quotes" if sandbox else "Nuitée hotel search quotes"
    )
    if not options:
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
