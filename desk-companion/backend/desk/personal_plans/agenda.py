"""Propose and recheck actual intervals. Only busy/free information leaves this module."""

from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..calendar import wall_to_utc
from ..schemas import EventInput
from ..store import DomainError
from ..tasks import TaskInput, TaskStep
from ..trip_planning.availability import DAY, read_calendar
from .preferences import defaults

MINUTE = timedelta(minutes=1)
PERIODS = {"morning": (8, 12), "afternoon": (13, 18), "evening": (18, 22)}
PROJECT = (
    ("Define the outcome and collect the material", "明确交付要求，整理资料"),
    ("Build the first complete version", "完成第一版，核对遗漏"),
    ("Rehearse, fix issues and back up the final version", "演练并修正问题，备份最终版本"),
)
MEAL = (
    ("Confirm headcount, dietary needs and area", "核对人数、忌口和方便见面的区域"),
    ("Compare restaurants, check opening hours and reserve", "比较餐厅，核对营业时间并联系订位"),
    ("Confirm the table and share the meeting details", "核实订位，再把时间地点发给同伴"),
)


class Missing(Exception):
    """An honest clarification when a plan can't be prepared."""

    def __init__(self, en, zh):
        self.en, self.zh = en, zh


class ShortWindow:
    """A verified calendar, but too little time. No incomplete draft can be saved."""

    def __init__(self, count, sessions, options):
        self.options = options
        en = f"Only {count} of {sessions} sessions fit before the deadline."
        zh = f"截止前只能排下 {count} 次，放不下 {sessions} 次。"
        if options:
            en += " I can try " + " or ".join(
                f"{s} × {m} minutes" for s, m in options
            ) + ". Which would you prefer?"
            zh += "可以试试" + "，或".join(f"{s} 次，每次 {m} 分钟" for s, m in options) + "。你想怎么调整？"
        else:
            en += " Which later deadline or time of day works for you?"
            zh += "可以改到哪天截止，或换个时段？"
        self.en, self.zh = en, zh


@dataclass
class Draft:
    title: str
    task: TaskInput | None = None
    events: list = field(default_factory=list)
    google: str | None = None
    applied: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    items: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    tracking: dict | None = None
    memory: dict | None = None
    source_id: str | None = None
    replacement: dict | None = None
    extended_until: datetime | None = None
    shortage: ShortWindow | None = None


def local_now(runtime, zone):
    return runtime.store.clock().astimezone(ZoneInfo(zone)).replace(tzinfo=None)


def check_state(state):
    if state in {"reconnect", "unavailable"}:
        raise Missing(
            "I couldn't verify Google Calendar. Please reconnect or retry before reserving time.",
            "Google 日历还没核实。重新连接或重试后再安排时间，我没有写入日历。",
        )


def bounds(event):
    return (
        wall_to_utc(event.start_local, event.timezone, reject_ambiguous=True),
        wall_to_utc(event.end_local, event.timezone, reject_ambiguous=True),
    )


def intervals(now, day, start, end, duration, zone, busy):
    """Half-hour grid. Do not place work inside a DST gap, fold or elapsed slot."""
    wall = datetime.combine(day, time(start))
    until = datetime.combine(day, time(end))
    while wall + duration <= until:
        if wall >= now + 15 * MINUTE:
            try:
                a = wall_to_utc(wall, zone, reject_ambiguous=True)
                b = wall_to_utc(wall + duration, zone, reject_ambiguous=True)
            except ValueError:
                pass
            else:
                if b - a == duration and not busy.overlaps(a, b):
                    yield wall
        wall += 30 * MINUTE


def task_for(title, zone, steps, due, now, lead):
    check = None
    if lead and due:
        first = max(due - lead * MINUTE, (now + 5 * MINUTE).replace(second=0, microsecond=0))
        if first < due:
            check = first
    return TaskInput(
        title=title,
        timezone=zone,
        due_local=due,
        check_in_local=check,
        follow_up_enabled=bool(check),
        next_step=steps[0],
        steps=[TaskStep(title=step) for step in steps],
    )


def meal_choice(brief, first, last, now, zone, busy, duration, choices, zh, notes):
    def say(en, cn):
        return cn if zh else en

    period = brief.period or "evening"
    start, end = PERIODS.get(period, (8, 22))
    default_time = {"morning": "09:00", "afternoon": "13:00", "evening": "19:00"}
    when = (
        brief.at
        or (choices.get("meal_time") if not brief.period else None)
        or default_time.get(period, "19:00")
    )
    target = time.fromisoformat(when)
    if not brief.period and (brief.at or choices.get("meal_time")):
        start, end = max(6, target.hour - 3), min(23, target.hour + 4)
    for index in range((last - first).days + 1):
        day = first + DAY * index
        if not allowed(day, brief):
            continue
        wanted = datetime.combine(day, target)
        a = wall_to_utc(wanted, zone, reject_ambiguous=True)
        b = wall_to_utc(wanted + duration, zone, reject_ambiguous=True)
        if wanted >= now + 15 * MINUTE and b - a == duration and not busy.overlaps(a, b):
            return [wanted]
        if brief.at and not brief.day:
            continue
        if start < end:
            options = list(intervals(now, day, start, end, duration, zone, busy))
            if options:
                alt = min(options, key=lambda t: (abs(t - wanted), t < wanted))
                notes.append(
                    say(
                        f"{when} is unavailable. {alt:%H:%M} is an alternative for your approval.",
                        f"{when} 不合适，改为 {alt:%H:%M} 的备选时间，等你确认。",
                    )
                )
                return [alt]
    raise Missing(
        "No clear meal slot in that period. What other day works?",
        "这段时间没有合适的聚餐空档。换哪天再找？",
    )


def allowed(day, brief):
    return not (
        (brief.weekdays == "weekends" and day.weekday() < 5)
        or (brief.weekdays == "weekdays" and day.weekday() >= 5)
    )


def _packing(brief, first, due, now, zone, busy, duration, choices):
    period = brief.period or choices.get("period")
    periods = [period] if period in PERIODS else ["morning", "afternoon", "evening"]
    slots = []
    for i in range((due.date() - first).days + 1):
        day = first + DAY * i
        if not allowed(day, brief):
            continue
        for name in periods:
            low, high = PERIODS[name]
            for start in intervals(now, day, low, high, duration, zone, busy):
                if start + duration <= due - 30 * MINUTE:
                    slots.append(start)
    # Maximal feasible packing of equal-length intervals gives a reliable failure condition.
    packed = []
    for s in slots:
        if not packed or s >= packed[-1] + duration + 30 * MINUTE:
            packed.append(s)
    return slots, packed


def work_slots(brief, first, due, now, zone, busy, duration, choices):
    """Spread blocks over days. Evaluate alternatives with the same busy-time snapshot."""
    sessions = brief.sessions or 3
    slots, packed = _packing(brief, first, due, now, zone, busy, duration, choices)
    if len(packed) < sessions:
        minutes = duration // MINUTE
        options = []
        # Equal-length packing is monotonic. Find the longest shorter
        # quarter-hour block which still fits the requested number of sessions.
        low, high = 1, (minutes - 1) // 15
        while low <= high:
            mid = (low + high) // 2
            _, trial = _packing(brief, first, due, now, zone, busy, 15 * mid * MINUTE, choices)
            if len(trial) >= sessions:
                low = mid + 1
            else:
                high = mid - 1
        if high:
            options.append((sessions, high * 15))
        if packed:
            options.append((len(packed), minutes))
        return ShortWindow(len(packed), sessions, options)
    dates = list(dict.fromkeys(t.date() for t in packed))
    if len(dates) >= sessions:
        # Avoid waiting until the last day when there is slack.
        if len(dates) > sessions and dates[-1] == due.date():
            dates.pop()
        days = [dates[round(i * (len(dates) - 1) / max(1, sessions - 1))] for i in range(sessions)]
        return [
            min(
                (t for t in slots if t.date() == day),
                key=lambda t: (abs(t.hour * 60 + t.minute - 10 * 60), t),
            )
            for day in days
        ]
    return [packed[round(i * (len(packed) - 1) / max(1, sessions - 1))] for i in range(sessions)]


def schedule(runtime, principal, brief, scope, facts, zh, replacement=None):
    def say(en, cn):
        return cn if zh else en

    zone = scope.timezone
    now = local_now(runtime, zone)
    meal = brief.kind == "meal"
    choices = defaults(facts, brief.kind)
    first = brief.earliest or (brief.day if meal and brief.day else now.date())
    last = brief.day or first + DAY * (6 - first.weekday() if meal and brief.earliest else 7)
    if (
        first < now.date()
        or last < first
        or last > now.date() + DAY * 365
        or last - first > DAY * 120
    ):
        raise Missing(
            "Please give a future window of up to 120 days.",
            "请给一个未来的时间段，跨度最多 120 天。",
        )
    start = wall_to_utc(datetime.combine(first, time.min), zone)
    end = wall_to_utc(datetime.combine(last + DAY * 2, time.min), zone)
    busy = read_calendar(
        runtime, principal, start, end, replacing=(replacement or {}).get("events", ())
    )
    check_state(busy.google)
    title = brief.title or (
        say("Group meal", "聚餐") if meal else say("Project preparation", "项目准备")
    )
    draft = Draft(title, google=busy.google, replacement=replacement)
    if not brief.day:
        draft.notes.append(
            say(
                f"Provisional choice in the window {first} – {last}.",
                f"没有确定具体哪天，先在 {first} 至 {last} 之间试排。",
            )
        )
        draft.summary.update(provisional=True)
    minutes = brief.minutes or choices.get("minutes") or (90 if meal else 60)
    duration = MINUTE * minutes
    period_label = {
        "morning": say("morning", "上午"),
        "afternoon": say("afternoon", "下午"),
        "evening": say("evening", "晚上"),
    }
    draft.applied = [
        period_label.get(v, str(v) + say(" min", " 分钟") if k == "minutes" else str(v))
        for k, v in choices.items()
        if not getattr(brief, k, None) and not (k == "meal_time" and (brief.at or brief.period))
    ]
    steps = brief.steps or [pair[int(zh)] for pair in (MEAL if meal else PROJECT)]
    if meal:
        prior_notes = len(draft.notes)
        starts = meal_choice(
            brief, first, last, now, zone, busy, duration, choices, zh, draft.notes
        )
        if len(draft.notes) > prior_notes:
            draft.summary.update(alternative=True)
        due = starts[0]
        draft.notes.append(
            say(
                "Only your availability was checked. No invitation or reservation.",
                "只查了你的空档，尚未联系同伴或预订餐厅。",
            )
        )
    else:
        due = datetime.combine(last, time.fromisoformat(brief.at or "17:00"))
        if not brief.at:
            draft.summary["assumed_time"] = True
        starts = work_slots(brief, first, due, now, zone, busy, duration, choices)
        if isinstance(starts, ShortWindow):
            draft.shortage = starts
            return draft
    lead = brief.prep_minutes if brief.prep_minutes is not None else (1440 if meal else 60)
    draft.task = task_for(title, zone, steps, due, now, lead if meal else 0)
    if lead and (due if meal else starts[0]) - lead * MINUTE <= now:
        draft.notes.append(
            say(
                "The requested advance reminder has already passed. I suggest the next few minutes.",
                "原定的提前提醒时间已过，先改为几分钟后，等你核对。",
            )
        )
    if not meal and lead:
        draft.task = draft.task.model_copy(
            update={
                "follow_up_enabled": True,
                "check_in_local": max(
                    starts[0] - lead * MINUTE, (now + 5 * MINUTE).replace(second=0, microsecond=0)
                ),
            }
        )
    kept = len(replacement["kept"]) if replacement else 0
    todo = [s for s in steps if not replacement or s not in replacement["done"]]
    for index, at in enumerate(starts):
        phase = round(index * (len(todo) - 1) / max(1, len(starts) - 1))
        draft.events.append(
            EventInput(
                title=title if meal else f"{title} · {kept + index + 1}/{kept + len(starts)}",
                start_local=at,
                end_local=at + duration,
                timezone=zone,
                color="peach" if meal else "lavender",
                notes="" if meal or not todo else todo[phase],
                location=brief.venue or "",
                calendar="personal" if meal else "study",
                reminder_minutes=[15] if lead else [],
            )
        )
    if replacement:
        if not brief.items:
            preserve_progress(draft, replacement)
        draft.summary.update(replacing=True)
        draft.summary.update(keep_calendar=bool(replacement["events"]))
        draft.notes.append(
            say(
                (f"Keep {kept} started or past sessions. " if kept else "")
                + "Only future sessions will move. Checked steps stay complete.",
                (f"保留已开始的 {kept} 段。" if kept else "")
                + "只替换未开始的日程，保留同一条待办和勾选进度。",
            )
        )
    return draft


def preserve_progress(draft, replacement):
    titles = {step.title for step in draft.task.steps}
    if set(replacement["done"]) - titles:
        raise Missing(
            "This revision would drop completed steps. Keep the original checklist.",
            "这次调整会覆盖已完成的步骤，已保留原清单。",
        )
    for step in draft.task.steps:
        step.done = step.title in replacement["done"]
    draft.task.next_step = next((s.title for s in draft.task.steps if not s.done), "")


def verify(runtime, principal, draft, *, db=None):
    from ..trip_planning.availability import desk_busy, Busy

    if not draft.events:
        return
    windows = [bounds(e) for e in draft.events]
    now = runtime.store.clock()
    begin, end = min(a for a, _ in windows), max(b for _, b in windows)
    excluded = (draft.replacement or {}).get("events", ())
    if db is None:
        busy = read_calendar(runtime, principal, begin, end, replacing=excluded)
        if busy.google in {"reconnect", "unavailable"} or busy.google != draft.google:
            raise DomainError("PLAN_CALENDAR_UNVERIFIED", 409)
    else:
        busy = Busy(
            desk_busy(runtime, principal, begin, end, db, replacing=excluded), "checked", now
        )
    if any(a <= now or busy.overlaps(a, b) for a, b in windows):
        raise DomainError("PLAN_CONFLICT", 409)
