"""Read free time privately. All intersection tests operate on absolute half-open intervals."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from time import monotonic
from zoneinfo import ZoneInfoNotFoundError

from ..calendar import expand_all, is_busy, wall_to_utc
from ..google_calendar import remaining_read_time
from ..store import DomainError

DAY = timedelta(days=1)
BEFORE = timedelta(hours=3)
AFTER = timedelta(hours=2)
_FIELDS = (
    "timeZone,nextPageToken,items(status,transparency,start,end,attendees(self,responseStatus))"
)


@dataclass(frozen=True)
class Busy:
    spans: tuple
    google: str
    checked: datetime

    def overlaps(self, start, end):
        return any(a < end and b > start for a, b in self.spans)

    def clashes(self, outbound, inbound):
        return self.overlaps(outbound[0] - BEFORE, inbound[1] + AFTER)


def desk_busy(runtime, principal, begin, end, db=None, *, replacing=()):
    if db is None:
        with runtime.store.connection() as connection:
            return desk_busy(runtime, principal, begin, end, connection, replacing=replacing)
    runtime.personal_context.require_owner_transaction(db, principal)
    return local_spans(runtime, begin, end, db, replacing=replacing)


def local_spans(runtime, begin, end, db, *, replacing=()):
    """Busy time only. Caller holds owner authorization or a scoped follow-up lease."""
    settings = runtime.store.settings(db)
    events, exceptions = runtime.store.data(db)
    if replacing:
        events = [e for e in events if e["id"] not in replacing or e["version"] != 1]
    rows = expand_all(events, exceptions, begin, end, settings["timezone"], include_conflicts=False)
    return tuple(
        (datetime.fromisoformat(row["start"]), datetime.fromisoformat(row["end"]))
        for row in rows
        if is_busy(row)
    )


def _bound(value, zone):
    if value.get("date") and "dateTime" not in value:
        local = datetime.combine(date.fromisoformat(value["date"]), time.min)
    elif value.get("dateTime") and "date" not in value:
        local = datetime.fromisoformat(value["dateTime"])
        if local.tzinfo is not None:
            return local.astimezone(UTC)
    else:
        raise ValueError("Ambiguous Google occurrence")
    return wall_to_utc(local, value.get("timeZone") or zone, reject_ambiguous=True)


def remote_busy(runtime, principal, begin, end):
    """Use the enrolled events.readonly scope, discard all fields except occupied intervals."""
    account = runtime.google
    session = principal["session"]
    with runtime.store.connection() as db:
        runtime.personal_context.require_owner_transaction(db, principal)
        if not account.account(db)["connected"]:
            return (), "not_connected"
        fence = account.check_fence(db, session)
        zone = runtime.store.settings(db)["timezone"]

    return protected_spans(runtime, begin, end, zone, lambda db: account.check_fence(db, session, fence))


def protected_spans(runtime, begin, end, zone, guard):
    """Verify the request's original authority before token access, every page and delivery."""
    account = runtime.google
    with runtime.store.connection() as db:
        guard(db)
    deadline = monotonic() + 15
    try:
        token = account.access_token()

        def get(url, params):
            nonlocal zone
            with runtime.store.connection() as db:
                guard(db)
            response = account._request(
                "GET",
                url,
                headers={"Authorization": "Bearer " + token},
                params={**params, "fields": _FIELDS, "maxAttendees": 1},
                timeout=min(10, remaining_read_time(deadline)),
            )
            zone = response.get("timeZone") or zone
            return response

        entries = account._list(get, begin, end)
        intervals = []
        for row in entries:
            if row.get("status") == "cancelled" or row.get("transparency") == "transparent":
                continue
            if any(
                person.get("self") and person.get("responseStatus") == "declined"
                for person in row.get("attendees", ())
            ):
                continue
            a, b = _bound(row["start"], zone), _bound(row["end"], zone)
            if b <= a:
                raise ValueError("Invalid meeting interval")
            intervals.append((a, b))
    except (
        DomainError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        ZoneInfoNotFoundError,
    ) as exc:
        # A failure is not evidence of an empty calendar. Re-check authorization
        # outside this block to distinguish a provider outage from revocation.
        expired = isinstance(exc, DomainError) and exc.code == "GOOGLE_RECONNECT_REQUIRED"
        result = (), "reconnect" if expired else "unavailable"
    else:
        result = tuple(intervals), "checked"
    with runtime.store.connection() as db:
        guard(db)
    return result


def read_calendar(runtime, principal, begin, end, *, replacing=()):
    remote, state = remote_busy(runtime, principal, begin, end)
    local = desk_busy(runtime, principal, begin, end, replacing=replacing)
    return Busy(tuple(sorted(set(remote + local))), state, runtime.store.clock())


def dates_for(query, today):
    if query.departure:
        day = query.departure
        last = day + DAY * query.nights
    else:
        day = max(query.earliest or (today + DAY * 3), today + DAY)
        last = query.latest or (day + DAY * 27)
    if day <= today or last > today + DAY * 360 or last - day < DAY * query.nights:
        raise DomainError("TRIP_DATES", 422)
    return day, last


def candidate_ranges(
    query, first, last, origin_zone, destination_zone, calendar, *, clear_edges=False
):
    """Prefilter impossible stays, then check actual flights (including both edge days) later."""
    possible = []
    skipped = 0
    for shift in range((last - first).days - query.nights + 1):
        day = first + DAY * shift
        back = day + DAY * query.nights
        # The traveller must be away for this entire interval, even on
        # the last departure of the first day and first flight home.
        core_start = datetime.combine(day + DAY, time.min, origin_zone) - BEFORE
        core_end = datetime.combine(back, time.min, destination_zone) + AFTER
        if core_end > core_start and calendar.overlaps(core_start, core_end):
            skipped += 1
            continue
        start = datetime.combine(day, time(6), origin_zone)
        end = datetime.combine(back, time(23), origin_zone)
        weekdays = sum((day + DAY * i).weekday() < 5 for i in range(query.nights + 1))
        if query.max_weekdays is not None and weekdays > query.max_weekdays:
            continue
        edge = int(calendar.overlaps(start, end))
        if clear_edges and edge:
            skipped += 1
            continue
        # Rank consecutive time off above a partial edge day. Prefer Friday
        # to Monday over a break that starts in the middle of the week.
        distance = min((day.weekday() - 4) % 7, (4 - day.weekday()) % 7)
        possible.append(((edge, weekdays, distance, day), (day, back)))
    ordered = [pair for _, pair in sorted(possible)]
    if not ordered:
        return [], skipped
    result = ordered[:1]
    # Prefer a different week with comparable time off.
    alternative = next(
        (
            pair
            for pair in ordered[1:]
            if abs((pair[0] - result[0][0]).days) >= max(7, query.nights + 1)
        ),
        None,
    )
    if alternative or len(ordered) > 1:
        result.append(alternative or ordered[1])
    if query.budget_hkd:
        # A hard ceiling is worth checking a different part of the week.
        # This never adds a window outside the requested interval.
        extra = next(
            (
                pair
                for pair in ordered
                if pair not in result
                and pair[0].weekday() not in {r[0].weekday() for r in result}
                and not calendar.overlaps(
                    datetime.combine(pair[0], time(6), origin_zone),
                    datetime.combine(pair[1], time(23), origin_zone),
                )
            ),
            None,
        )
        if extra:
            result.append(extra)
    return sorted(result), skipped


@dataclass
class CalendarCheck:
    begin: datetime
    end: datetime
    busy: Busy
    windows: list
    skipped: int
    excluded: list


def screen(runtime, principal, query, defaults, origin_zone, dest_zone):
    """Use the owner's fixed duration when given. Only shorten an assumed stay."""
    today = runtime.store.clock().astimezone(origin_zone).date()
    flexible_duration = "nights" in defaults and "dates" in defaults
    if flexible_duration:
        first, last = dates_for(query.model_copy(update={"nights": 1}), today)
        length = min(4 if query.pace == "relaxed" else 3, (last - first).days)
        query = query.model_copy(update={"nights": length})
        defaults.discard("shorter")
    else:
        first, last = dates_for(query, today)
    nearby = bool(query.departure and not query.fixed_dates and not query.latest)
    search_end = min(last + DAY * 14, today + DAY * 360) if nearby else last
    begin = datetime.combine(first, time.min, origin_zone) - DAY
    end = datetime.combine(search_end, time.min, dest_zone) + DAY * 4
    busy = read_calendar(runtime, principal, begin, end)
    windows, skipped = candidate_ranges(query, first, last, origin_zone, dest_zone, busy)
    if not windows and nearby:
        windows, skipped = candidate_ranges(query, first, search_end, origin_zone, dest_zone, busy)
        if windows:
            defaults.add("alternative")
    if flexible_duration:
        for length in range(query.nights, 0, -1):
            trial = query.model_copy(update={"nights": length})
            clear, count = candidate_ranges(
                trial, first, last, origin_zone, dest_zone, busy, clear_edges=True
            )
            if clear:
                query, windows, skipped = trial, clear, count
                break
        if query.nights < (4 if query.pace == "relaxed" else 3):
            defaults.add("shorter")
    excluded = []
    if skipped:
        # Return only a few day labels. Never disclose event subjects, locations or people.
        for offset in range((last - first).days + 1):
            d = first + DAY * offset
            at = datetime.combine(d, time.min, origin_zone)
            if busy.overlaps(at, at + DAY) and not any(a <= d <= b for a, b in windows):
                excluded.append(d.isoformat())
                if len(excluded) == 4:
                    break
    return query, CalendarCheck(begin, end, busy, windows, skipped, excluded)
