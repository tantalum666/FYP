"""Resolve only explicit, owner-approved preferences and disclose provisional choices."""

import re
from collections import defaultdict

from ..flight_booking.nuitee_travellers import FIXTURES
from ..preference_scope import opted_out
from ..personal_plans.preferences import defaults as personal_defaults
from .availability import DAY
from .brief import TripRequest, explicit_mode, normalized
from .places import locate

DEFAULTS = {
    "只坐直飞": ("nonstop", True),
    "只坐直飞航班": ("nonstop", True),
    "只选直飞": ("nonstop", True),
    "直飞优先": ("preference", "time"),
    "不坐红眼航班": ("avoid_red_eye", True),
    "不要红眼航班": ("avoid_red_eye", True),
    "时间优先": ("preference", "time"),
    "价格优先": ("preference", "price"),
    "酒店优先": ("preference", "comfort"),
    "更在意酒店品质": ("preference", "comfort"),
    "nonstop only": ("nonstop", True),
    "no red-eye flights": ("avoid_red_eye", True),
    "lowest price": ("preference", "price"),
    "more time": ("preference", "time"),
}


def saved_values(facts):
    values = defaultdict(set)
    for fact in facts:
        if fact.get("source") not in {"owner", "assistant_confirmed"}:
            continue
        body = normalized(fact["body"]).strip().rstrip(".。")
        if not (
            m := re.fullmatch(
                r"(?:(?:我(?:的)?|出差或)?(?:旅行|出行|旅游|坐飞机|搭飞机)(?:时|一般|通常|偏好|习惯|一向|都|总是)*[：:，, ]*"
                r"|(?:我(?:一般|通常|总是|每次)?)"
                r"|(?:my )?travel preferences?[: ]+|i (?:usually |always )?)(.{1,45})",
                body,
            )
        ):
            continue
        pref = m[1]
        if match := re.fullmatch(r"(?:从(.{1,20})(?:出发|起飞)|fly from ([a-z ]+))", pref):
            city, codes = locate(match[1] or match[2])
            if city and codes:
                values["origin"].add(codes[0])
        elif match := re.fullmatch(
            r"(?:每人)?(?:需要|要|带)?(?:托运)?(\d{1,2})(?:公斤|kg)(?:托运)?行李", pref
        ):
            if 1 <= int(match[1]) <= 60:
                values["checked_bag_kg"].add(int(match[1]))
        elif pref in DEFAULTS:
            key, value = DEFAULTS[pref]
            values[key].add(value)
    for key, value in personal_defaults(facts, "travel").items():
        values[key].add(value)
    return {k: next(iter(v)) for k, v in values.items() if len(v) == 1}


class BriefError(Exception):
    """A missing or conflicting user constraint, before any provider lookup."""


def merge(query, prior):
    if query.action != "revise":
        return query, set()
    changes = query.model_dump(exclude_none=True, exclude={"action", "number"})
    data = prior.query.model_dump()
    assumptions = prior.assumptions.difference(
        k for k in changes if k not in {"clear_budget", "flexible_dates"}
    )
    assumptions -= {"memory_" + key for key in changes}
    assumptions.discard("alternative")
    assumptions.discard("date_change")
    if query.nights:
        assumptions.discard("shorter")
    if query.clear_budget:
        data["budget_hkd"] = None
    if query.clear_return_limit:
        data["return_by"] = None
    if query.flexible_dates or query.earliest or query.latest:
        data.update(departure=None, return_date=None, earliest=None, latest=None)
    if query.departure:
        data.update(return_date=None, earliest=None, latest=None)
    if query.nights:
        data["return_date"] = None
    if query.destination and locate(query.destination)[0] != locate(prior.query.destination)[0]:
        data.update(hotel_name=None, area=None)
    if query.area:
        data["hotel_name"] = None
    if query.hotel_name:
        data["area"] = None
    data.update(changes)
    return TripRequest.model_validate(data), assumptions


def weekend_preference(query, prior, words, defaults):
    """A long weekend overlaps weekdays. Only a firm instruction makes that impossible."""
    text = normalized(words)
    weekend = re.search(r"周末|星期六.{0,5}星期天|\bweekends?\b", text)
    strict = re.search(
        r"(?:只能?|限|仅|必须|一定要|绝对|就限).{0,7}(?:周末|周六|星期六)|"
        r"周末(?:限定|两天|以内|才有空|才行)|周六.{0,6}周日|"
        r"平日|工作日|请假|调休|周一到周五|"
        r"\b(?:only|strictly|must|no (?:time off|leave)|weekdays?|workdays?)\b",
        text,
    )
    if strict or (prior and prior.query.max_weekdays == 0):
        defaults.discard("around_weekend")
        return query
    if weekend:
        defaults.add("around_weekend")
    # Do not repeat an impossible limit inferred by the model on a later
    # price-only refinement of the same long weekend.
    if "around_weekend" in defaults and query.nights > 1 and query.max_weekdays == 0:
        return query.model_copy(update={"max_weekdays": None})
    return query


def resolve(request, prior, words, facts, timezone, production):
    if request.action in {"refresh", "retry"}:
        query, defaults = prior.query, set(prior.assumptions)
        defaults.discard("alternative")
        defaults.discard("date_change")
    else:
        query, defaults = merge(request, prior)
    if request.action in {"plan", "revise"} and (request.skip_defaults or opted_out(words)):
        # Keep the owner's explicit changes. Only values still marked as
        # inherited can be discarded during a revision of the same trip.
        inherited = {name for name in defaults if name.startswith("memory_")}
        query = query.model_copy(update={
            **{name.removeprefix("memory_"): None for name in inherited},
            "skip_defaults": True,
        })
        defaults -= inherited
    if request.action == "plan":
        saved = {} if query.skip_defaults else saved_values(facts)
        if query.return_date and query.departure:
            saved.pop("nights", None)
        if query.hotel_name:
            saved.pop("hotel_brand", None)
        updates = {key: value for key, value in saved.items() if getattr(query, key) is None}
        if updates:
            defaults.update("memory_" + key for key in updates)
            query = query.model_copy(update=updates)
    city, destinations = locate(query.destination)
    if not city or not destinations:
        raise BriefError("unsupported")
    if not query.origin and timezone == "Asia/Hong_Kong":
        query = query.model_copy(update={"origin": "HKG"})
        defaults.add("origin")
    origin_city, airports = locate(query.origin)
    if not origin_city or not airports:
        raise BriefError("origin")
    if set(airports).intersection(destinations):
        raise BriefError("same")
    origin = airports[0]
    default_values = {"adults": 1, "preference": "balanced", "nonstop": False, "checked_bag_kg": 0}
    for key, val in default_values.items():
        if getattr(query, key) is None:
            query = query.model_copy(update={key: val})
            defaults.add(key)
    if not query.nights:
        query = query.model_copy(update={"nights": 4 if query.pace == "relaxed" else 3})
        defaults.add("nights")
    if query.return_date:
        if not query.departure:
            query = query.model_copy(update={"departure": query.return_date - DAY * query.nights})
        count = (query.return_date - query.departure).days
        if not 1 <= count <= 21 or (request.nights and request.nights != count):
            raise BriefError("dates")
        query = query.model_copy(update={"nights": count})
        defaults.discard("nights")
    if not query.departure:
        defaults.add("dates")
    else:
        defaults.discard("dates")
    mode = explicit_mode(words) or query.environment or ("production" if production else "sandbox")
    if mode == "sandbox" and query.adults > len(FIXTURES):
        raise BriefError("party")
    if mode == "sandbox" and not query.nationality:
        defaults.add("nationality")
        query = query.model_copy(update={"nationality": "HK"})
    if mode == "production" and "nationality" in defaults:
        query = query.model_copy(update={"nationality": None})
    query = query.model_copy(update={"environment": mode})
    if query.departure and re.search(
        r"必须这|只能这|日期固定|不能改期|不要改期|只限这|就这几天|exact dates|fixed dates",
        normalized(words),
    ):
        query = query.model_copy(update={"fixed_dates": True})
    query = weekend_preference(query, prior if request.action != "plan" else None, words, defaults)
    return query, defaults, origin, city, destinations
