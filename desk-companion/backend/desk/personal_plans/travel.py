"""An approved itinerary is a brief plus evidence of identity, never a reusable checkout."""

from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

from ..calendar import iso
from ..personal_context import fingerprint
from ..schemas import EventInput
from ..store import DomainError
from ..trip_planning.availability import (
    AFTER,
    BEFORE,
    Busy,
    local_spans,
    protected_spans,
    read_calendar,
)
from ..trip_planning.brief import TripRequest
from ..trip_planning.comparison import compare
from ..trip_planning.places import locate
from ..trip_planning.presentation import money, present
from ..trip_planning.service import LIFETIME, Plan
from .agenda import Draft, Missing, check_state, local_now, task_for


def fare_key(fare):
    return fingerprint(
        {
            k: fare.get(k)
            for k in (
                "account_version",
                "outbound",
                "inbound",
                "currency",
                "passenger_count",
                "checked_bags",
                "checked_bag_kg",
                "fare_conditions",
            )
        }
    )


def room_key(room):
    return fingerprint(
        {k: room.get(k) for k in ("hotel", "name", "room", "board", "refundable_tag")}
    )


def itinerary(runtime, brief, scope, plan, number, zh, words):
    from ..price_watches import requested_target

    def say(en, cn):
        return cn if zh else en

    if not plan or not plan.options:
        raise Missing(
            "Please refresh the trip and choose a current option.",
            "需要一套有效的机酒方案。重新查价后再跟进。",
        )
    index = number or plan.focused or plan.selected or 1
    if not 1 <= index <= len(plan.options):
        raise Missing("Choose one of the displayed options.", "请按当前卡片里的编号选择。")
    item = plan.options[index - 1][0]
    check_state(plan.google)
    window = item.batch.window
    q = plan.query
    city = locate(q.destination)[0]
    dest = city.label(zh)
    outbound = item.out[0] - BEFORE
    back = item.back[1] + AFTER
    zone = ZoneInfo(scope.timezone)

    def wall(stamp):
        return stamp.astimezone(zone).replace(tzinfo=None, second=0, microsecond=0)

    start, end = wall(outbound), wall(back)
    title = say(f"{dest} trip", f"{dest}行程")
    route = f"{plan.origin} ⇄ {item.airport}"
    flights = " / ".join(str(f["flight"]) for f in item.fare["outbound"] + item.fare["inbound"])
    hotel = " · ".join(
        x for x in [item.hotel.get("name"), item.hotel.get("room"), item.hotel.get("board")] if x
    )
    legs = [
        {
            "flight": f["flight"],
            "from": f["origin"],
            "to": f["destination"],
            "depart": f["departs"][:16],
            "arrive": f["arrives"][:16],
        }
        for f in item.fare["outbound"] + item.fare["inbound"]
    ]
    label = (
        say("Sandbox estimate", "沙盒试算")
        if q.environment == "sandbox"
        else say("Estimate", "查询估价")
    )
    event = EventInput(
        title=say("Tentative · ", "暂定 · ") + title,
        timezone=scope.timezone,
        start_local=start,
        end_local=end,
        busy=False,
        color="blue",
        notes=say("Tentative only. No reservation.", "行程备忘，尚未预订。") + " " + route,
        reminder_minutes=[] if brief.prep_minutes == 0 else [60],
    )
    steps = [
        say("Check documents, entry requirements and insurance", "核对证件、入境要求和保险"),
        say(f"Recheck {route} flights, bags and total", f"核对 {route} 航班、行李和总价"),
        say(
            "Recheck room, full stay, cancellation terms and taxes",
            "核对房型、全程房价、取消条款和税费",
        ),
        say(
            "Verify both orders and payment receipts separately",
            "分别核实机票、酒店的订单和付款回执",
        ),
        say("Arrange transfers, check in and pack", "安排接送、办理值机并收拾行李"),
    ]
    steps.extend(brief.steps or [])
    task = task_for(
        title,
        scope.timezone,
        steps,
        start,
        local_now(runtime, scope.timezone),
        2880 if brief.prep_minutes is None else brief.prep_minutes,
    )
    # Canonical fields only. No offer IDs, hotel directory, user input, tokens or contact data.
    fixed = TripRequest(
        destination=city.name,
        origin=plan.origin,
        departure=window.start,
        return_date=window.end,
        fixed_dates=True,
        nights=(window.end - window.start).days,
        adults=q.adults,
        checked_bag_kg=q.checked_bag_kg,
        nationality=q.nationality,
        environment=q.environment,
        nonstop=q.nonstop,
        avoid_red_eye=q.avoid_red_eye,
        return_by=q.return_by,
        refundable=q.refundable,
        preference=q.preference,
        hotel_brand=q.hotel_brand,
        pace=q.pace,
    )
    amount = requested_target(words) or {}
    if amount.get("kind") in {"air", "hotel", "shop"}:
        raise Missing(
            "This compares flights plus accommodation. What is your combined HKD target?",
            "这里跟进整趟机酒小计。两项合起来想降到多少港币？",
        )
    if amount.get("requires_amount") and not brief.budget_hkd:
        raise Missing(
            "What is your combined target in Hong Kong dollars?", "机酒合起来想降到多少港币？"
        )
    limit = (
        amount.get("ceiling_minor")
        or (brief.budget_hkd * 100 if brief.budget_hkd else plan.watch_target)
        or item.total - 1
    )
    target = min(limit, item.total - 1)
    tracking = {
        "query": fixed.model_dump(mode="json", exclude_none=True),
        "airport": item.airport,
        "start": iso(outbound),
        "end": iso(back),
        "fare": fare_key(item.fare),
        "room": room_key(item.hotel),
        "account": item.fare["account_version"],
        "stay_account": item.batch.hotel_version,
        "initial": item.total,
        "itinerary": {
            "legs": legs,
            "stay": hotel,
            "checkin": str(window.start),
            "checkout": str(window.end),
        },
        "air": item.fare["total_minor"],
        "stay": item.hotel["amount_minor"],
        "target": target,
        "google": plan.google,
        "google_version": scope.google_version,
        "zone": scope.timezone,
        "conditions": {
            "budget_hkd": q.budget_hkd,
            "hotel_name": q.hotel_name,
            "area": q.area,
            "max_weekdays": q.max_weekdays,
            "fixed_dates": bool(q.fixed_dates),
        },
    }
    return Draft(
        title,
        task,
        [event],
        google=plan.google,
        source_id=plan.id,
        tracking=tracking,
        summary={
            "mode": q.environment,
            "target_minor": target,
            "subtotal_minor": item.total,
            "itinerary": tracking["itinerary"],
            "air_minor": tracking["air"],
            "stay_minor": tracking["stay"],
            "number": index,
            "party": q.adults,
            "bag": q.checked_bag_kg,
            "route": route,
            "nationality": q.nationality,
            "flight": flights,
            "hotel": hotel,
        },
        notes=[
            f"{label} · {route} · {flights}",
            hotel,
            say(
                "Includes 3 hours before departure and 2 hours after landing. The calendar note is free time until confirmed.",
                "含去程前 3 小时和返程后 2 小时。暂定备忘不占忙时，不会自动预订或付款。",
            ),
        ],
    )


def protected_calendar(runtime, spec, guard):
    start, end = datetime.fromisoformat(spec["start"]), datetime.fromisoformat(spec["end"])
    remote, status = (), spec["google"]
    if status == "checked":
        remote, status = protected_spans(runtime, start, end, spec["zone"], guard)
    check_state(status)
    with runtime.store.connection() as db:
        guard(db)
        local = local_spans(runtime, start, end, db)
    return Busy(local + remote, status, runtime.store.clock())


def exact_quote(runtime, spec, guard, principal=None):
    """Requery one airport, one pair of dates and both components. Never prebook to get a price."""
    query = TripRequest.model_validate(spec["query"])
    windows = [(query.departure, query.return_date)]
    city = locate(query.destination)[0]
    provider = runtime.live_flight_checkouts
    rates = provider.nuitee if query.environment == "sandbox" else provider.production_rates
    guard()
    rates.require_account(spec["account"])
    batches, faults = runtime.trip_plans.inventory.fetch(
        query, city, query.origin, (spec["airport"],), windows, principal, guard
    )
    batch = batches[0]
    if faults:
        raise DomainError("PLAN_QUOTES_UNAVAILABLE", 502)
    if batch.hotel_version != spec["stay_account"]:
        raise DomainError("APP_CONNECTION_CHANGED", 409)
    batch.flights = [r for r in batch.flights if fare_key(r) == spec["fare"]]
    batch.room_pool = [r for r in batch.room_pool if room_key(r) == spec["room"]]
    return query, windows, batches


def resume(runtime, principal, scope, spec, guard, zh):
    """Create a new login-scoped card for the original pair only after calendar and supplier checks."""
    start, end = datetime.fromisoformat(spec["start"]), datetime.fromisoformat(spec["end"])
    if start <= runtime.store.clock():
        raise Missing(
            "This trip has already started. Please choose new dates.",
            "原行程已经开始，请换新的日期。",
        )
    busy = read_calendar(runtime, principal, start, end)
    check_state(busy.google)
    guard()
    if busy.overlaps(start, end):
        raise Missing(
            "There is a conflict with the original trip. Try new dates before checkout.",
            "日历与原行程有冲突。请选择其他日期再核价，原安排保留。",
        )
    try:
        query, windows, batches = exact_quote(runtime, spec, guard, principal)
    except DomainError as e:
        if e.code not in {
            "PLAN_QUOTES_UNAVAILABLE",
            "APP_CONNECTION_CHANGED",
            "FLIGHT_NUITEE_SANDBOX_DISCONNECTED",
            "FLIGHT_NUITEE_PRODUCTION_DISCONNECTED",
        }:
            raise
        raise Missing(
            "I could not confirm fresh prices for both components. No old quote was used.",
            "机票或酒店暂时查不到新报价，未沿用旧价。",
        ) from None
    busy = read_calendar(runtime, principal, start, end)
    guard()
    check_state(busy.google)
    options, stats = compare(batches, query, busy, runtime.store.clock())
    if busy.overlaps(start, end) or not options:
        raise Missing(
            "The original itinerary is unavailable or has changed. I kept your plan and made no substitution.",
            "日历、航班或房型条件有变化，没法核实原组合。我保留了安排，没有替换或下单。",
        )
    item = options[0][0]
    expires = min(datetime.fromisoformat(item.fare["expires_at"]), runtime.store.clock() + LIFETIME)
    stats.update(skipped=0, busy_dates=[])
    plan = Plan(
        uuid4().hex,
        scope,
        query,
        set(),
        query.origin,
        (spec["airport"],),
        windows,
        batches,
        stats,
        set(),
        busy.google,
        iso(busy.checked),
        iso(expires),
        options,
        selected=1,
        focused=1,
    )
    runtime.trip_plans._save(plan)
    result = present(plan, zh)
    delta = item.total - spec["initial"]
    change = money(abs(delta))
    comparison = (
        (
            f"比保存时{'贵' if delta > 0 else '便宜'} {change}。"
            if zh
            else f"{change} {'higher' if delta > 0 else 'lower'} than when you saved it. "
        )
        if delta
        else ("与保存时同价。" if zh else "Unchanged from the saved estimate. ")
    )
    result["message"] = comparison + result["message"]
    return result


def alternatives(runtime, principal, chat, spec, guard, zh, on_event):
    """Compare fresh choices without changing the approved trip or relaxing its constraints."""
    guard()
    data = {**spec["query"], **spec.get("conditions", {})}
    query = TripRequest.model_validate(data)
    result = runtime.trip_plans.reply(
        principal, chat, query, "", "zh" if zh else "en", on_event=on_event, apply_defaults=False
    )
    guard()
    result["message"] = (
        "原安排保留，以下是重新比较的结果。"
        if zh
        else "Your saved itinerary is unchanged. Here is a fresh comparison. "
    ) + result["message"]
    return result
