"""Coordinate one trip request without granting additional tool or transaction authority."""

import re
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from threading import BoundedSemaphore, RLock
from time import monotonic
from typing import NamedTuple
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import ValidationError

from ..calendar import iso
from ..conversation import Conversations, preceding_user
from ..flight_booking.timetable import _zone
from ..store import DomainError
from ..turn_activity import note_tool
from .availability import DAY, Busy, desk_busy, read_calendar, screen
from .brief import TripRequest, local_request, normalized, resume_reference
from .comparison import compare, next_tradeoff
from .handoff import open_review
from .inventory import Inventory
from .places import locate
from .preferences import BriefError, resolve
from .presentation import present, problem

LIFETIME = timedelta(minutes=8)
MAX_PLANS = 32


class Scope(NamedTuple):
    owner: str
    chat_id: str
    task_id: str | None
    history_epoch: int
    history_generation: int
    settings_version: int
    timezone: str
    google_version: str | None
    revision: str
    memories: tuple


@dataclass
class Plan:
    id: str
    scope: Scope
    query: TripRequest
    assumptions: set
    origin: str
    destinations: tuple
    windows: list
    batches: list
    stats: dict
    faults: set
    google: str
    checked_at: str
    expires_at: str
    options: list
    selected: int | None = None
    problem: str | None = None
    focused: int | None = None


def previous_id(chat, voice_turn=None):
    last = preceding_user(chat, voice_turn)
    reference = last.get("shown_offer")
    return reference[1] if reference and reference[0] == "trip" else last.get("trip_parent")


class TripPlans:
    def __init__(self, runtime):
        self.runtime = runtime
        self.store = runtime.store
        self.inventory = Inventory(runtime)
        self.active = BoundedSemaphore(2)
        self.lock = RLock()
        self.entries = {}

    def _scope(self, principal, chat, db=None):
        if db is None:
            with self.store.connection() as conn:
                return self._scope(principal, chat, conn)
        self.runtime.personal_context.require_owner_transaction(db, principal)
        who = Conversations.owner(principal)
        if (
            not who
            or chat.owner != who
            or chat.attachment_ids
            or self.runtime.voice.conversations.entries.get(chat.id) is not chat
        ):
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        if chat.task_id:
            from ..tasks import OPEN

            if self.runtime.tasks.get(db, chat.task_id)["status"] not in OPEN:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        state = self.runtime.home_history._state(db)
        settings = self.store.settings(db)
        account = self.runtime.google.account(db)
        memories = tuple(
            (row["id"], row["version"])
            for row in db.execute(
                "SELECT id, version FROM owner_memories WHERE state='active' "
                "AND (expires_at IS NULL OR expires_at>?) ORDER BY id",
                (iso(self.store.clock()),),
            )
        )
        return Scope(
            who,
            chat.id,
            chat.task_id,
            state["epoch"],
            state["generation"],
            settings["version"],
            settings["timezone"],
            account.get("version"),
            chat.revision,
            memories,
        )

    def _save(self, plan):
        with self.lock:
            self._purge()
            while len(self.entries) >= MAX_PLANS:
                self.entries.pop(next(iter(self.entries)))
            self.entries[plan.id] = plan

    def intent(self, words, chat, voice_turn=None):
        if not chat:
            return None
        from ..recall import zone_of

        prior = previous_id(chat, voice_turn)
        if not prior and (match := resume_reference(normalized(words))):
            prior = self._last_shown(chat, match)
        if prior and re.fullmatch(
            r"(?:好|好啊|那|那就|让我|可以|嗯|行|\s)*(?:先)?(?:看看|看一下|看一眼)(?:吧|这套|那个|这个|替代方案)?|show me (?:that|the) (?:one|alternative)",
            normalized(words),
        ):
            with self.lock:
                self._purge()
                plan = self.entries.get(prior)
                hint = plan and plan.stats.get("tradeoff")
            if hint:
                changes = {
                    "nonstop": {"nonstop": False},
                    "avoid_red_eye": {"avoid_red_eye": False},
                    "return_by": {"clear_return_limit": True},
                }
                return TripRequest(action="revise", **changes[hint["condition"]])
        direct = local_request(
            words, bool(prior), self.store.clock().astimezone(zone_of(self.runtime)).date()
        )
        if (
            direct
            and prior
            and preceding_user(chat, voice_turn).get("trip_parent")
            and direct.action not in {"show", "plan", "flights", "hotel"}
        ):
            # A price or an ordinal just after a component card refers to that component.
            return None
        return direct

    def _last_shown(self, chat, match):
        # Only an explicit travel reference can reach past a topic switch.
        # A bare position or “cheaper” never reaches into an older card.
        city = locate(match["city"])[0] if match["city"] else None
        with self.lock:
            self._purge()
            for turn in reversed(chat.items):
                ref = turn.get("shown_offer")
                if not ref or ref[0] != "trip":
                    continue
                plan = self.entries.get(ref[1])
                if plan and (
                    not match["city"] or city and city == locate(plan.query.destination)[0]
                ):
                    return ref[1]
        return None

    def _purge(self):
        now = self.store.clock()
        for key, plan in list(self.entries.items()):
            expiry = datetime.fromisoformat(plan.expires_at)
            if (
                now >= expiry + timedelta(minutes=20)
                or plan.scope.chat_id not in self.runtime.voice.conversations.entries
            ):
                self.entries.pop(key, None)
            elif now >= expiry and plan.problem != "expired":
                # Retain only the search brief so a fresh check need not start from scratch.
                self.entries[key] = replace(
                    plan,
                    batches=[],
                    options=[],
                    stats={"skipped": 0},
                    windows=[],
                    selected=None,
                    focused=None,
                    problem="expired",
                    faults=set(),
                )

    def forget(self, chat_id):
        with self.lock:
            self.entries = {k: v for k, v in self.entries.items() if v.scope.chat_id != chat_id}

    def _read(self, ident, scope, *, allow_refresh=False):
        with self.lock:
            self._purge()
            plan = self.entries.get(ident)
        if not plan or plan.scope != scope or (plan.problem == "expired" and not allow_refresh):
            return None
        return plan

    def focus(self, principal, payload):
        """Remember the tab the owner is viewing for 'this one'. No selection or seller call."""
        with self.lock:
            self._purge()
            plan = self.entries.get(payload.id)
        chat = self.runtime.voice.conversations.entries.get(plan.scope.chat_id) if plan else None
        if (
            not chat
            or previous_id(chat) != payload.id
            or plan.scope.owner != Conversations.owner(principal)
            or not 1 <= payload.number <= len(plan.options)
            or self._scope(principal, chat) != plan.scope
        ):
            raise DomainError("CONVERSATION_NOT_FOUND", 404)
        with self.lock:
            if self.entries.get(plan.id) is not plan or previous_id(chat) != payload.id:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
            self.entries[plan.id] = replace(plan, focused=payload.number)
        return {"focused": payload.number}

    def history(self, ident, principal, zh):
        with self.lock:
            self._purge()
            plan = self.entries.get(ident)
        if not plan or plan.scope.owner != Conversations.owner(principal) or plan.scope.task_id:
            return None
        chat = self.runtime.voice.conversations.entries.get(plan.scope.chat_id)
        if not chat:
            return None
        try:
            if self._scope(principal, chat) != plan.scope:
                return None
        except DomainError:
            return None
        return present(plan, zh)["trip_plan"]

    def replay(self, principal, chat, ident, language):
        plan = self._read(ident, self._scope(principal, chat))
        return present(plan, language == "zh") if plan else problem("expired", language == "zh")

    def reply(
        self,
        principal,
        chat,
        request,
        words,
        language,
        *,
        ident=None,
        voice_turn=None,
        on_event=None,
    ):
        zh = language == "zh"
        scope = self._scope(principal, chat)
        text = normalized(words)
        refusals = re.sub(
            r"不要红眼(?:航班)?|不想去太远|不要转机|不用请假|不要真实(?:下单|预订|付款)", "", text
        )
        if re.search(
            r"不想去|不去|取消旅行|只(?:看|查|要)(?:机票|航班|酒店)|只(?:是|想)聊|"
            r"(?:别|不要|不用|不许|无需|不准|不想让你).{0,10}(?:日历|日程|航班|机票|酒店|看行程|规划)|"
            r"\b(?:do not|don't|never|without)\b.{0,30}\b(?:calendar|schedule|check|plan|search|flight|hotel)",
            refusals,
        ):
            return problem("withdrawn", zh)
        if re.search(
            r"小孩|孩子|小朋友|儿童|婴儿|宝宝|未成年|\b(?:children|kids?|infants?|child)\b", text
        ):
            return problem("party", zh)
        if re.search(
            r"美元|美金|人民币|日元|日圆|泰铢|欧元|英镑|\b(?:usd|cny|jpy|eur|gbp)\b", text
        ):
            return problem("currency", zh)
        if ident and previous_id(chat, voice_turn) != ident:
            return problem("expired", zh)
        reference = ident or previous_id(chat, voice_turn)
        if request.action == "show" and (match := resume_reference(text)):
            reference = self._last_shown(chat, match)
        previous = self._read(
            reference, scope, allow_refresh=request.action in {"refresh", "revise", "show"}
        )

        def guard(db=None):
            if self._scope(principal, chat, db) != scope:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)

        if request.action != "plan" and not previous:
            return problem("expired", zh)
        if not self.active.acquire(blocking=False):
            return problem("busy", zh)
        try:
            if request.action in {"show", "select", "flights", "hotel"}:
                result = self._review(previous, request, principal, chat, guard, language)
                if result is not None:
                    return result
                # Never substitute a new itinerary for an explicit selection.
                # Bring back a fresh comparison for the owner's decision.
                fresh = self._search(
                    TripRequest(action="refresh"),
                    previous,
                    scope,
                    principal,
                    guard,
                    words,
                    zh,
                    on_event,
                )
                notice = (
                    "日历有新冲突，原方案已暂停。我重新查了一遍。"
                    if zh
                    else "A new calendar conflict stopped this selection. I checked again. "
                )
                return {**fresh, "message": notice + fresh["message"]}
            return self._search(request, previous, scope, principal, guard, words, zh, on_event)
        except (ValidationError, ValueError, OverflowError, ZoneInfoNotFoundError):
            return problem("dates", zh)
        except DomainError as exc:
            if exc.code in {
                "PRIVATE_CONTEXT_HIDDEN",
                "OWNER_SIGN_IN_REQUIRED",
                "CONVERSATION_SCOPE_CHANGED",
            }:
                raise
            return problem(
                {
                    "TRIP_DATES": "dates",
                    "TRIP_CHANGED": "changed",
                    "APP_CONNECTION_CHANGED": "scope",
                    "GOOGLE_NOT_CONNECTED": "scope",
                    "IMPORT_EXPIRED": "scope",
                }.get(exc.code, "no_handoff"),
                zh,
            )
        finally:
            self.active.release()

    def _review(self, plan, request, principal, chat, guard, language):
        zh = language == "zh"
        number = request.number or plan.focused or plan.selected or 1
        if not plan.options and request.action == "show":
            return present(plan, zh)
        if not 1 <= number <= len(plan.options):
            return problem("number", zh)
        option = plan.options[number - 1][0]
        start = min(row.out[0] for row, _ in plan.options) - DAY
        end = max(row.back[1] for row, _ in plan.options) + DAY
        busy = read_calendar(self.runtime, principal, start, end)
        guard()
        if busy.google in {"unavailable", "reconnect"}:
            return problem("calendar", zh)
        if busy.clashes(option.out, option.back) or (
            request.action == "show"
            and any(busy.clashes(row.out, row.back) for row, _ in plan.options)
        ):
            return None
        if not self._read(plan.id, plan.scope):
            return problem("expired", zh)
        if request.action == "show":
            return present(plan, zh)
        if request.action == "select":
            selected = replace(
                plan,
                id=uuid4().hex,
                selected=number,
                focused=number,
                google=busy.google,
                checked_at=iso(busy.checked),
            )
            self._save(selected)
            return present(selected, zh)

        def check(db=None):
            guard(db)
            if not self._read(plan.id, plan.scope):
                raise DomainError("TRIP_CHANGED", 409)
            if db is not None:
                intervals = desk_busy(self.runtime, principal, start, end, db)
                if Busy(intervals, busy.google, busy.checked).clashes(option.out, option.back):
                    raise DomainError("TRIP_CHANGED", 409)

        answer = open_review(
            self.runtime, principal, chat, plan, number, request.action, language, check
        )
        return {**answer, "trip_parent": plan.id}

    def _search(self, request, prior, scope, principal, guard, words, zh, on_event):
        def progress(en, cn):
            if on_event:
                on_event({"type": "preview", "text": cn if zh else en})

        live = self.runtime.live_flight_checkouts
        production = bool(
            live.production_rates.account().get("connected")
            and self.runtime.hotel_rates.profiles[False]
        )
        facts = self.runtime.memory.active_facts() if request.action == "plan" else ()
        try:
            query, defaults, origin, city, destinations = resolve(
                request, prior, words, facts, scope.timezone, production
            )
        except BriefError as issue:
            return problem(str(issue), zh)
        mode = query.environment
        origin_zone = ZoneInfo(_zone(origin))
        dest_zone = ZoneInfo(_zone(destinations[0]))
        progress("Checking the whole trip against your calendar…", "正在核对整段行程和日历安排…")
        started = monotonic()
        query, check = screen(self.runtime, principal, query, defaults, origin_zone, dest_zone)
        guard()
        windows, busy = check.windows, check.busy
        note_tool("trip_calendar", busy.google, duration_ms=round((monotonic() - started) * 1000))
        reason = None
        if not windows:
            reason = "weekdays" if query.max_weekdays is not None else "dates"
        elif mode == "production" and not production:
            reason = "production"
        elif mode == "production" and not query.nationality:
            reason = "nationality"
        elif mode == "sandbox" and not (
            live.nuitee.account().get("connected") and self.runtime.hotel_rates.profiles[True]
        ):
            reason = "sandbox"

        batches, faults, stats, options = [], set(), {}, []
        expires = self.store.clock() + LIFETIME
        if not reason:
            source = "Nuitée 沙盒" if mode == "sandbox" else "Nuitée"
            periods = " / ".join(f"{a.month}.{a.day}–{b.month}.{b.day}" for a, b in windows)
            progress(
                f"Comparing return flights and stays for {periods}…",
                f"已筛选 {periods}，正在用 {source} 比较往返航班和酒店…",
            )

            def update(flights, hotels, done, total):
                progress(
                    f"{done}/{total} checks done. Comparing {flights} fares and {hotels} stays…",
                    f"已完成 {done}/{total} 项查询，收到 {flights} 个航班报价、{hotels} 个房价，正在比对…",
                )

            started = monotonic()
            earlier = prior if request.action == "revise" and not prior.faults else None
            batches, faults = self.inventory.fetch(
                query,
                city,
                origin,
                destinations,
                windows,
                principal,
                guard,
                progress=update,
                prior=earlier,
            )
            if any(b.reused for b in batches):
                expires = min(expires, datetime.fromisoformat(prior.expires_at))
            note_tool(
                "trip_inventory",
                "partial" if faults else "ok",
                duration_ms=round((monotonic() - started) * 1000),
            )
            guard()
            # A calendar edit during a slow supplier response can invalidate a window.
            current = desk_busy(self.runtime, principal, check.begin, check.end)
            busy = replace(busy, spans=tuple(set(busy.spans + current)))
            options, stats = compare(batches, query, busy, self.store.clock())
            if options:
                if (
                    request.action == "revise"
                    and prior.options
                    and not request.departure
                    and not request.earliest
                    and locate(prior.query.destination)[0] == city
                ):
                    before = prior.options[(prior.focused or prior.selected or 1) - 1][0]
                    if before.batch.window != options[0][0].batch.window:
                        defaults.add("date_change")
                expires = min(
                    expires, *(datetime.fromisoformat(o.fare["expires_at"]) for o, _ in options)
                )
                if expires <= self.store.clock():
                    return problem("expired", zh)
            elif stats.get("lowest_minor"):
                reason = "budget"
            elif change := next_tradeoff(batches, query, busy, self.store.clock()):
                reason = "conditions"
                stats["tradeoff"] = change
            elif stats["conflicts"]:
                reason = "dates"
            elif faults:
                reason = "failed"
            elif not stats["flights"]:
                reason = "no_flight"
            elif not stats["rooms"]:
                reason = "no_hotel"
            else:
                reason = "conditions"
        stats.update(skipped=check.skipped, busy_dates=check.excluded)
        guard()
        plan = Plan(
            uuid4().hex,
            scope,
            query,
            defaults,
            origin,
            destinations,
            windows,
            batches,
            stats,
            faults,
            busy.google,
            iso(busy.checked),
            iso(expires),
            options,
            problem=reason,
        )
        self._save(plan)
        return present(plan, zh)
