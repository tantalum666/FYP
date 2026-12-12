"""Expand the traveller's airport choices into independent read-only searches."""

from datetime import datetime, timedelta
from itertools import product
import re
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, model_validator

from ..calendar import iso
from ..commerce_quotes import Airport, Day
from ..schemas import StrictModel
from ..store import DomainError
from .live_fares import LiveFlightQuery
from .timetable import travel_summary
from .provider import FlightNumber, HKDLimit, minor

_SEPARATOR = r"\s*(?:/|,|，|、|\bor\b|\band\b|或|和)\s*"
_CODES = r"[A-Za-z]{3}(?:" + _SEPARATOR + r"[A-Za-z]{3})*"
SEARCH_WINDOW = timedelta(minutes=3)
_TEST = re.compile(
    r"沙盒|(?:测试|測試|模拟|模擬)(?:航班|机票|機票|订票|訂票|单|單|环境|環境)|\b(?:sandbox|rehearsal|fictional flight|test (?:flight|booking|ticket|mode))\b",
    re.I,
)
_REAL = re.compile(
    r"真实|真實|实单|實單|(?:不要|不用|别用|別用)(?:\s*(?:Nuit[ée]e|LetsFG)\s*|.{0,3})(?:测试|測試|模拟|模擬|沙盒|sandbox)|"
    r"\b(?:real|live) (?:flight|fare|booking)|\b(?:not|no|without|avoid|(?:do not|don['’]t) (?:use|want)) "
    r"(?:(?:a|the|any) )?(?:test|sandbox|simulated)\b",
    re.I,
)
_NEGATED_PURCHASE = re.compile(
    r"(?:不要|不用|[别別]|不想|不必|避免|不|[无無][需須]|禁止)\s*(?:[进進]行|[发發]起)?\s*"
    r"(?:真[实實]|[实實][际際]|真的?)\s*(?:下[单單]|支付|付[款费費]|扣[款钱錢]|出票|[预預]?[订訂][房票]?|[购購][买買])"
    r"|\b(?:no|without|avoid|not|do not|don['’]t)\s+(?:a\s+)?(?:real|live)\s+(?:purchase|booking|payment|charge)\b",
    re.I,
)
_FLIGHT = re.compile(r"机票|機票|航班|机场|機場|\b(?:flights?|airports?|airfare|tickets?)\b", re.I)
_TEST_CONTINUATION = re.compile(
    r"(?:(?:那(?:就|么|麼)?|我[们們]|先|就|[请請]|[帮幫]我|好的?)[\s,，]*)*"
    r"(?:[走跑做来來试試用](?:一遍|一轮|一輪|一下|一次|个|個)?)?"
    r"(?:测试|測試|沙[盒箱]|演示|演练|演練|模拟|模擬)(?:模式|流程|一遍|一下|卡)?(?:吧)?"
    r"|(?:switch to |use |let['’]s (?:do|run) (?:a )?)?(?:the |a )?(?:sandbox|test)(?: mode| run| card)?",
    re.I,
)
_EITHER = re.compile(
    r"(?:两个|兩個|两个机场|兩個機場|这两个|這兩個|两边|兩邊)?(?:都行|都可以|没偏好|沒偏好|都查)|(?:either|both)(?: airports?)?(?: (?:is fine|are fine|works?|work for me))?",
    re.I,
)


def _airport_choice(text):
    # "Both airports are fine" contains the word airport. It answers a choice
    # in the current trip and carries the seller selected for that trip.
    new_search = re.search(
        r"买|買|订|訂|另.{0,4}(?:查|飞|飛)|搜|帮我查|幫我查|\b(?:book|buy|new trip|find|search)\b",
        text,
        re.I,
    )
    return len(text) <= 100 and _EITHER.search(text) and not new_search


def test_mode_continuation(words):
    """The same short request can follow a hotel or a flight. The caller binds the trip."""
    return bool(_TEST_CONTINUATION.fullmatch(words.strip(" .,，。!！?？")))


def _recent_trip(chat):
    for item in reversed(getattr(chat, "items", ())):
        if item.get("role") != "user" or item.get("tool_context"):
            continue
        ref = item.get("shown_offer")
        words = item.get("text", "")
        if (ref and ref[0] != "flight") or re.search(
            r"酒店|[订訂]房|入住|退房|[购購]物|商店|\b(?:hotel|shopping|shopify|checkout)\b", words, re.I
        ):
            break
        yield words


def explicit_test(message, chat):
    if real_fare_requested(message):
        return False
    if _TEST.search(message):
        return True
    if _FLIGHT.search(message) and not _airport_choice(message):
        return False
    for text in _recent_trip(chat):
        if _FLIGHT.search(text) and not _airport_choice(text):
            return bool(_TEST.search(text))
    return False


def real_fare_requested(message):
    # "Don't make a real booking" constrains execution. It says nothing
    # about which inventory to read. Preserve an actual request for live rates.
    return bool(_REAL.search(_NEGATED_PURCHASE.sub("", message)))


_TEST_PAYMENT = re.compile(
    r"(?:测试|測試|演示|模拟|模擬)(?:卡|付款|支付|购票|購票|航班|[机機]票|[买買订訂][机機]?票)|"
    r"沙盒|[试試][买買]|\b(?:sandbox|test (?:card|payments?|purchases?|flights?|tickets?|bookings?)|"
    r"demo (?:booking|flight)|simulated payment)\b", re.I,
)


def nuitee_test_requested(message, chat, *, classroom=False, enrolled=False):
    """A test account must never substitute for a real travel request."""
    for text in [message, *_recent_trip(chat)]:
        if real_fare_requested(text):
            return False
        if classroom and re.search(
            r"课堂(?:演示|沙盒)|課堂(?:演示|沙盒)|\bclassroom (?:demo|sandbox)\b", text, re.I
        ):
            return not re.search(r"\bLetsFG\b", text, re.I)
        if (classroom and enrolled and (text == message or _FLIGHT.search(text))
                and not re.search(r"LetsFG|Nuit[ée]e", text, re.I)
                and (_TEST_PAYMENT.search(text) or test_mode_continuation(text))):
            return True
        if (
            not classroom
            and re.search(r"(?<![A-Za-z])nuit[ée]e(?![A-Za-z])", text, re.I)
            and _TEST.search(text)
        ):
            return True
        if (_FLIGHT.search(text) and not _airport_choice(text)) or _TEST.search(text):
            return False
    return False


def checkout_seller(message, chat, *, test_only=False, enrolled=False, live_provider="letsfg",
                    environment=None):
    """Resolve voice and text quotes against the buyer's requested inventory."""
    if test_only and real_fare_requested(message):
        raise DomainError("FLIGHT_CLASSROOM_TEST_ONLY", 409)
    agency = test_only or nuitee_test_requested(message, chat, classroom=True, enrolled=enrolled)
    if agency or nuitee_test_requested(message, chat):
        return "nuitee_sandbox", agency
    if not real_fare_requested(message) and (
        environment == "sandbox" or explicit_test(message, chat)
        or _TEST_PAYMENT.search(message) or test_mode_continuation(message)
    ):
        # A rehearsal may have been expressed several turns before the dates.
        # The model describes inventory only. The desk picks the merchant.
        if not re.search(r"\bLetsFG\b", message, re.I) and (
            enrolled or live_provider == "nuitee_production"
        ):
            return "nuitee_sandbox", enrolled
        raise DomainError("FLIGHT_TEST_SELLER_UNAVAILABLE", 409)
    return live_provider, False


def accepted_airports(arguments, message, chat):
    """Keep both explicitly offered airports if the model narrowed an either/or answer."""
    if not _EITHER.fullmatch(message.strip().strip("。.!！")):
        return arguments
    previous = next(
        (i["text"] for i in reversed(getattr(chat, "items", ())) if i.get("role") == "assistant"),
        "",
    )
    question = re.split(r"[。.!！\n]", previous.strip())[-1].strip()
    if not question.endswith(("?", "？")):
        return arguments
    named = list(re.finditer(r"[(（]([A-Z]{3})[)）]", question))
    if len(named) == 2 and re.search(
        r"还是|還是|或者|或|\bor\b|/", question[named[0].end() : named[1].start()], re.I
    ):
        codes = [m[1] for m in named]
    else:
        pair = re.search(
            r"(?<![A-Z])([A-Z]{3})\s*(?:还是|還是|或|or|/)\s*([A-Z]{3})(?![A-Z])", question
        )
        codes = list(pair.groups()) if pair else []
    if len(set(codes)) != 2:
        return arguments
    sides = [side for side in ("origin", "destination") if set(arguments[side]) & set(codes)]
    if len(sides) == 1 and set(arguments[sides[0]]) <= set(codes):
        other = "origin" if sides[0] == "destination" else "destination"
        if len(arguments[other]) * len(codes) > 4:
            raise DomainError("FLIGHT_DIFFERENT_SEARCH_TERMS", 422)
        return {**arguments, sides[0]: codes}
    return arguments


def airport_codes(value):
    # Older function calls sometimes put the display label around the IATA list.
    # Parse a full code list, never guess codes from place names or arbitrary prose.
    if isinstance(value, str):
        label = re.fullmatch(r"[^()（）]{1,80}\s*[(（]([^()（）]+)[)）]", value.strip())
        codes = label[1] if label else value.strip()
        if re.fullmatch(_CODES, codes, re.I):
            value = re.split(_SEPARATOR, codes, flags=re.I)
    if isinstance(value, list) and all(isinstance(s, str) for s in value):
        return list(dict.fromkeys(s.strip().upper() for s in value))
    return value


Airports = Annotated[
    list[Airport], Field(min_length=1, max_length=4), BeforeValidator(airport_codes)
]


class MarketFlightRequest(StrictModel):
    origin: Airports = Field(description="All accepted departure airport IATA codes as an array.")
    destination: Airports = Field(
        description="All accepted arrival airport IATA codes as an array. For either of two airports include BOTH codes, never a city label."
    )
    departure: Day
    return_date: Day | None = None
    adults: int = Field(default=1, ge=1, le=9, strict=True)
    checked_bag_kg: int = Field(
        default=0,
        ge=0,
        le=60,
        strict=True,
        description="Required checked baggage per adult in kilograms.",
    )
    nonstop: bool = Field(default=False, strict=True)
    flight_number: FlightNumber | None = None
    airline: str | None = Field(default=None, pattern=r"^[A-Z0-9]{2}$")
    max_hkd: HKDLimit | None = None
    avoid_calendar_conflicts: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def itinerary(self):
        if (
            set(self.origin) & set(self.destination)
            or len(self.origin) * len(self.destination) > 4
            or self.return_date
            and self.return_date < self.departure
        ):
            raise ValueError(
                "Choose distinct routes, chronological dates and up to four airport pairs"
            )
        return self

    def routes(self):
        return [
            dict(origin=a, destination=b, state="queued")
            for a, b in product(self.origin, self.destination)
        ]

    def query(self, route):
        return LiveFlightQuery(
            origin=route["origin"],
            destination=route["destination"],
            departure=self.departure,
            return_date=self.return_date,
            adults=self.adults,
            checked_bags=self.adults if self.checked_bag_kg else 0,
            checked_bag_kg=self.checked_bag_kg or None,
            nonstop=self.nonstop,
            carrier=self.airline,
            flight_number=self.flight_number.replace(" ", "") if self.flight_number else None,
        )


class FlightSearchInput(MarketFlightRequest):
    environment: Literal["sandbox", "production"] | None = Field(
        default=None,
        description=(
            "Use sandbox for an explicit test, demo or rehearsal of this trip, even when "
            "the traveller gave that instruction before the route or dates. Use production "
            "for actual fares. Leave null if unspecified. Never infer test from another task."
        ),
    )


def prepare_search(service, arguments, message, chat, *, itinerary_seller=None):
    """Resolve the requested inventory once for both text and voice, outside the itinerary."""
    from .itinerary_text import stated_checked_weight

    query = FlightSearchInput.model_validate(arguments)
    provider, agency = checkout_seller(
        message if itinerary_seller is None else itinerary_seller,
        chat if itinerary_seller is None else None,
        test_only=service.classroom,
        enrolled=service.test_purchase_available,
        live_provider=service.live_supplier,
        environment=query.environment,
    )
    itinerary = query.model_dump(mode="json", exclude={"environment"})
    if not query.checked_bag_kg and (weight := stated_checked_weight(message)):
        itinerary["checked_bag_kg"] = weight
    return accepted_airports(itinerary, message, chat), provider, agency


TOOL = {
    "name": "live_flight_search",
    "description": "Search passenger fares at the desk-selected supplier in this chat. The desk selects sandbox inventory only for an explicit test. Adult travelers only. Carry dates, party, baggage and every airport the owner accepts from the preceding turns. Either airport means search both. Read-only: never books, holds or pays.",
    "parameters": FlightSearchInput.model_json_schema(),
}


def combine(left, right):
    """Two read calls may describe the same search, one airport per call."""
    left = FlightSearchInput.model_validate(left).model_dump()
    right = FlightSearchInput.model_validate(right).model_dump()
    sides = {"origin", "destination"}
    if any(left[k] != right[k] for k in left.keys() - sides):
        raise DomainError("FLIGHT_DIFFERENT_SEARCH_TERMS", 422)
    origin, destination = (
        list(dict.fromkeys(left[k] + right[k])) for k in ("origin", "destination")
    )
    requested = set(product(left["origin"], left["destination"])) | set(
        product(right["origin"], right["destination"])
    )
    if (
        len(requested) > 4
        or set(product(origin, destination)) != requested
        or set(origin) & set(destination)
    ):
        raise DomainError("FLIGHT_DIFFERENT_SEARCH_TERMS", 422)
    return {**left, "origin": origin, "destination": destination}


def route_key(offer):
    # A supplier may reuse identifiers for different airport pairs.
    first, last = offer["outbound"][0], offer["outbound"][-1]
    return offer["search_id"], first["origin"], last["destination"]


def route_for(row, offer):
    key = route_key(offer)
    for route in row["route_searches"]:
        if (route.get("search_id"), route["origin"], route["destination"]) == key:
            return route
    raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)


def source_for(row, offer):
    request = MarketFlightRequest.model_validate(row["market"])
    route = route_for(row, offer)
    spec = {
        "kind": "flight",
        "origin": route["origin"],
        "destination": route["destination"],
        "adults": request.adults,
        "departure": request.departure,
        "return_date": request.return_date,
        "checked_bag_kg": request.checked_bag_kg,
        "nonstop": request.nonstop,
        "currency": "HKD",
        "budget_minor": minor(request.max_hkd) if request.max_hkd is not None else None,
    }
    return {
        "provider": row.get("provider", "letsfg"),
        "label": {
            "nuitee_sandbox": "Nuitée Sandbox",
            "nuitee_production": "Nuitée Connect",
        }.get(row.get("provider"), "LetsFG"),
        "request": spec,
        "currency": "HKD",
        "listed_minor": offer["fare_minor"],
        "url": offer.get("booking_url"),
        "bags": request.adults if request.checked_bag_kg else 0,
        "bag_kg": None,
        "outbound": offer["outbound"],
        "inbound": offer["inbound"],
    }


def calendar_clear(store, offer):
    from .calendar_fit import check_itineraries

    sectors = [{"segments": legs} for legs in (offer["outbound"], offer["inbound"]) if legs]
    with store.connection() as db:
        return all(state == "clear" for state in check_itineraries(store, db, sectors))


def offer_price(offer):
    # Unknown fees stay visible as unknown. A known total includes the party and bags.
    total = offer.get("total_minor")
    return total if type(total) is int and total > 0 else offer["fare_minor"]


def offer_order(offer):
    return not offer["ready"], offer_price(offer)


def shortlist(offers, anchors=()):
    """Reserve a place for each airport, and for the eligible fare and time leaders."""
    ordered = sorted(offers, key=offer_order)
    head = sorted(anchors, key=offer_order)
    wanted = {id(o) for o in head}
    if len(ordered) > 8:
        measured = []
        for offer in ordered:
            if (
                offer.get("ready")
                and type(offer.get("total_minor")) is int
                and offer["total_minor"] > 0
            ):
                trip = travel_summary(offer)
                if trip:
                    seconds, stops = trip
                    measured.append((offer, offer["total_minor"], seconds, stops))
        for choices in (measured, [m for m in measured if m[3] == 0]):
            if choices:
                cheapest = min(choices, key=lambda m: (m[1], m[3], m[2]))
                fastest = min(choices, key=lambda m: (m[2], m[1], m[3]))
                wanted.update((id(cheapest[0]), id(fastest[0])))
    for o in ordered:
        if len(wanted) >= 8:
            break
        wanted.add(id(o))
    first = {id(o) for o in head}
    return head + [o for o in ordered if id(o) in wanted and id(o) not in first]


def calendar_matches(store, offers):
    from .calendar_fit import check_itineraries

    trips = [
        [{"segments": segments} for segments in (o["outbound"], o["inbound"]) if segments]
        for o in offers
    ]
    with store.connection() as db:
        fit = iter(check_itineraries(store, db, [part for trip in trips for part in trip]))
    # Consume both directions even when the first conflicts.
    matches = [tuple(next(fit) for _ in trip) for trip in trips]
    return [
        offer
        for offer, states in zip(offers, matches, strict=True)
        if states and all(s == "clear" for s in states)
    ]


def lookup_route(service, principal, row, request, route, *, start_only=False):
    """Return one airport pair without holding the checkout lock during supplier I/O."""
    if service.store.clock() >= datetime.fromisoformat(row["search_deadline"]):
        return {**route, "state": "unavailable", "reason": "supplier_timeout"}
    query = request.query(route)
    try:
        provider = service.provider_for(row)
        if start_only and row.get("provider") == "letsfg" and route["state"] == "queued":
            result = provider.search(query, principal=principal, start_only=True)
        else:
            result = provider.search(query, principal=principal, search_id=route.get("search_id"))
    except DomainError as error:
        if error.code in {"OWNER_SIGN_IN_REQUIRED", "PRIVATE_CONTEXT_HIDDEN", "LETSFG_ACCOUNT_CHANGED"}:
            raise
        return {**route, "state": "unavailable", "reason": error.code}
    route = dict(route, state=result["state"], search_id=result.get("search_id"), reason=result.get("reason"))
    offers = result.get("offers", [])
    if request.max_hkd is not None:
        offers = [o for o in offers if offer_price(o) <= minor(request.max_hkd)]
    if request.avoid_calendar_conflicts:
        offers = calendar_matches(service.store, offers)
    if offers or route["state"] != "searching":
        route.update(matched_count=len(offers), offers=shortlist(offers))
    if route["state"] == "offers" and not offers:
        route.update(state="no_verified_offer", reason="no_matching_itinerary")
    return route


def publish(service, principal, row, routes, *, incremental=False):
    groups = [route.get("offers", []) for route in routes]
    pending = any(r["state"] in {"queued", "searching"} for r in routes)
    leaders = [group[0] for group in groups if group]
    offers = shortlist((o for group in groups for o in group), leaders)
    positions = {}
    if incremental:
        # A later airport must not move the first fare while the traveller says
        # “select the first one”. Show one leader per finished pair until done.
        shown = {}
        for offer in row["offers"] + (leaders if pending else offers):
            shown.setdefault((route_key(offer), offer["offer_id"]), offer)
        offers = list(shown.values())[:8]
        # Keep only the append-only versions of this search. A click from
        # before a late airport arrived may select a previously visible row.
        positions = {**row.get("published_counts", {}), str(row["version"] + 1): len(offers)}
    state = "searching" if pending else ("offers" if offers else "market_empty")
    service._write(principal, row, route_searches=routes, state=state, offers=offers, selected=None,
                   published_counts=positions)


def poll(service, principal, row, *, start_only=False):
    request = MarketFlightRequest.model_validate(row["market"])
    routes = [
        lookup_route(service, principal, row, request, route, start_only=start_only)
        if route["state"] in {"queued", "searching"} else route
        for route in row["route_searches"]
    ]
    if service._sync_source(principal, row):
        publish(service, principal, row, routes)


def initial(request, now):
    return {
        "market": request.model_dump(mode="json"),
        "active": True,
        "route_searches": request.routes(),
        "search_deadline": iso(now + SEARCH_WINDOW),
        "offers": [],
        "selected": None,
        "receipt": {},
    }
