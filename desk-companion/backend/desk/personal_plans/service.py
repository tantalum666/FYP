"""Coordinate scoped previews and explicit owner decisions in the existing conversation."""

import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from threading import RLock
from uuid import uuid4

from ..conversation import Conversations, preceding_user
from ..planning_scope import Scope, plan_scope
from ..preference_scope import another_buyer, opted_out
from ..store import DomainError
from ..turn_activity import note_tool
from ..trip_planning.presentation import say
from ..trip_planning.service import previous_id
from . import agenda, amendments, decisions, intent, patterns, records, shopping, tracking, travel
from .agenda import Draft, Missing
from .brief import Brief
from .presentation import message, preference_draft, preview

TTL = timedelta(minutes=10)


@dataclass(frozen=True)
class Review:
    id: str
    scope: Scope
    brief: Brief
    draft: Draft
    deadline: datetime


def before(chat, voice_turn=None):
    return preceding_user(chat, voice_turn).get("shown_offer") or (None, None)


def answer(card, zh):
    return {**say(message(card, zh)), "kind": "personal_plan", "personal_plan": card}


def adjustments(entry, zh):
    shortage = entry.draft.shortage
    return {
        **say(shortage.zh if zh else shortage.en, clarify=True),
        "schedule_options": {
            "id": entry.id,
            "choices": [{"sessions": s, "minutes": m} for s, m in shortage.options],
            "expires": entry.deadline.isoformat(),
        },
    }


def expired():
    return Missing(
        "Please reopen My plans or prepare a new preview. Nothing changed.",
        "这份预览已失效。说「我的安排」查看已保存的计划，或重新试排。没有做任何修改。",
    )


class PersonalPlans:
    def __init__(self, runtime):
        self.runtime, self.store = runtime, runtime.store
        self.lock = RLock()
        self.reviews = {}
        with self.store.connection(write=True) as db:
            tracking.initialize(db)
        self.store.on_owner_signout = self.signed_out

    def signed_out(self, db, owner):
        tracking.signed_out(self.runtime, db, owner)

    def stop_for_task(self, db, ident):
        for row in db.execute(
            """SELECT * FROM personal_arrangements
                WHERE next_check IS NOT NULL AND (task_id=? OR parent=?)""",
            (ident, ident),
        ).fetchall():
            tracking.stop(self.runtime, db, row)

    def scope(self, principal, chat, db=None):
        return plan_scope(self.runtime, principal, chat, db)

    def intent(self, words, chat, voice_turn=None):
        if not words or not chat or chat.attachment_ids:
            return None
        from ..recall import zone_of

        # Date arithmetic is only needed for a complete meal or work request.
        # Avoid a SQLite read for every incremental speech fragment.
        topic, ref = before(chat, voice_turn)
        if topic == "personal" and "第" in words:
            current = self._entry(ref)
            if current and current.draft.shortage:
                match = re.fullmatch(r"(?:那就|选|按|用|试试|就)?第([一二12])(?:个|种|个方案|种方案)(?:吧)?[。！]?", words.strip())
                if match:
                    index = 0 if match[1] in "一1" else 1
                    options = current.draft.shortage.options
                    if index < len(options):
                        count, minutes = options[index]
                        return Brief(kind="revise", sessions=count, minutes=minutes)
            elif current and current.draft.items:
                topic = "shopping_lines"
        return intent.direct(
            words,
            topic,
            lambda: self.store.clock().astimezone(zone_of(self.runtime)).date(),
        )

    def forget(self, db, principal, chat):
        with self.lock:
            self.reviews = {k: v for k, v in self.reviews.items() if v.scope.chat_id != chat}
        for row in db.execute(
            "SELECT * FROM personal_arrangements WHERE owner=? AND chat=?",
            (Conversations.owner(principal), chat),
        ).fetchall():
            tracking.stop(self.runtime, db, row)

    def _entry(self, ident, scope=None, *, refresh=False):
        with self.lock:
            now = self.store.clock()
            for key, value in tuple(self.reviews.items()):
                if value.scope.chat_id not in self.runtime.voice.conversations.entries:
                    self.reviews.pop(key)
                elif value.deadline <= now:
                    # Keep a short-lived buyer brief for "try again". It cannot
                    # be shown, approved, or used to open a merchant checkout.
                    if value.deadline + timedelta(minutes=20) <= now or value.brief.kind not in {
                        "trip",
                        "shopping",
                        "meal",
                        "project",
                    }:
                        self.reviews.pop(key)
                    elif value.draft.task:
                        stripped = Draft(
                            "",
                            source_id=value.draft.source_id,
                            replacement=value.draft.replacement,
                            tracking=value.draft.tracking,
                        )
                        self.reviews[key] = Review(
                            key, value.scope, value.brief, stripped, value.deadline
                        )
            item = self.reviews.get(ident)
            if item and (refresh or item.deadline > now) and (not scope or item.scope == scope):
                return item

    def _cache(self, scope, brief, draft):
        now = self.store.clock()
        deadline = now + TTL
        if draft.source_id:
            plan = self.runtime.trip_plans._read(draft.source_id, scope)
            if not plan:
                raise expired()
            deadline = min(deadline, datetime.fromisoformat(plan.expires_at))
        if draft.tracking:
            draft.extended_until = tracking.extended_until(now, draft.tracking)
        for row in draft.items:
            if row.get("expires_at"):
                deadline = min(deadline, datetime.fromisoformat(row["expires_at"]))
        entry = Review(uuid4().hex, scope, brief, draft, deadline)
        with self.lock:
            self._entry(None)
            while len(self.reviews) >= 40:
                self.reviews.pop(next(iter(self.reviews)))
            self.reviews[entry.id] = entry
        return entry

    def _saved(self, db, principal, parent, ident):
        return records.view(
            self.runtime, db, records.owned(self.runtime, db, principal, parent, ident)
        )

    def read(self, principal, parent, ident):
        with self.store.connection() as db:
            return self._saved(db, principal, parent, ident)

    def history(self, ident, principal, zh):
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            if db.execute(
                "SELECT 1 FROM personal_arrangements WHERE id=? AND parent IS NULL", (ident,)
            ).fetchone():
                return self._saved(db, principal, None, ident)
        entry = self._entry(ident)
        if (
            not entry
            or entry.scope.task_id is not None
            or entry.scope.owner != Conversations.owner(principal)
        ):
            return None
        chat = self.runtime.voice.conversations.entries.get(entry.scope.chat_id)
        if not chat:
            return None
        try:
            if not entry.draft.shortage and entry.scope == self.scope(principal, chat):
                return self.card(entry, principal, zh)
        except DomainError:
            return None
        return None

    def card(self, entry, principal, zh):
        with self.store.connection() as db:
            if db.execute("SELECT 1 FROM personal_arrangements WHERE id=?", (entry.id,)).fetchone():
                return self._saved(db, principal, entry.scope.task_id, entry.id)
        if entry.brief.kind == "list":
            ids = entry.draft.summary["plans"]
            plans = []
            with self.store.connection() as db:
                for ident in ids:
                    plans.append(self._saved(db, principal, entry.scope.task_id, ident))
            return {**preview(self.runtime, entry, zh), "plans": plans}
        return preview(self.runtime, entry, zh)

    def reply(
        self,
        principal,
        chat,
        request,
        words,
        language,
        key,
        *,
        control=None,
        voice_turn=None,
        on_event=None,
        replay=None,
    ):
        zh = language == "zh"
        scope = self.scope(principal, chat)

        def guard(db=None):
            if scope != self.scope(principal, chat, db):
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)

        try:
            if replay:
                entry = self._entry(replay, scope)
                if not entry:
                    raise expired()
                if entry.draft.shortage:
                    guard()
                    return adjustments(entry, zh)
                return answer(self.card(entry, principal, zh), zh)
            if re.search(
                r"不要(?:查|看|安排|跟进|保存|记录|记住)|先别查|不用(?:查|安排|记住)|别看.{0,4}日历|"
                r"取消请求|^(?:算了|停下)|\b(?:do not|don.t|without) (?:look|check|read|access|save|plan)",
                words,
                re.I,
            ):
                raise Missing("I won't start this check.", "好，这次不继续查询或安排。")
            return self._prepare(
                principal,
                chat,
                scope,
                guard,
                request,
                words,
                zh,
                key,
                control,
                voice_turn,
                on_event,
            )
        except Missing as exc:
            return say(exc.zh if zh else exc.en, clarify=True)
        except (ValueError, OverflowError):
            return say(
                "时间或条件需要再核对，请告诉我想改哪一项。"
                if zh
                else "Please check the time and constraints. Nothing was saved.",
                clarify=True,
            )

    def _prepare(
        self, principal, chat, scope, guard, request, words, zh, key, control, voice_turn, on_event
    ):
        def label(en, cn):
            return cn if zh else en

        def progress(en, cn):
            if on_event:
                on_event({"type": "preview", "text": label(en, cn)})

        runtime = self.runtime
        parent = scope.task_id
        previous, ref = before(chat, voice_turn)
        reload_preview = bool(control and control.action == "refresh")
        entry = self._entry(ref, scope, refresh=reload_preview) if previous == "personal" else None
        if request.kind == "return_to_list":
            if previous == "product":
                for turn in reversed(chat.items):
                    linked = turn.get("shown_offer")
                    if not linked or linked[0] != "personal":
                        continue
                    origin = self._entry(linked[1], scope)
                    if origin and any(i.get("token") == ref for i in origin.draft.items):
                        # A seller change invalidates the old subtotal. Do not
                        # silently return stale prices or extend the lease.
                        pricing = shopping.unchanged(
                            runtime, principal, chat, origin, origin.brief, (), zh
                        )
                        if not pricing.summary.get("complete"):
                            raise Missing(
                                "Prices changed. Please compare again.",
                                "原商品或价格已变化，请重新比价。",
                            )
                        guard()
                        previous_card = self.card(origin, principal, zh)
                        if previous_card["stage"] == "saved":
                            previous_card = {
                                **previous_card,
                                "items": pricing.items,
                                **pricing.summary,
                            }
                        return answer(previous_card, zh)
                    break
            raise Missing(
                "I can't verify an active list for this seller.", "没找到和当前商家对应的有效清单。"
            )
        if request.kind == "item":
            n = request.number
            if not entry or not n or n > len(entry.draft.items):
                raise Missing(
                    "Which line of the current shopping list?", "想核对当前购物清单的第几项？"
                )
            guard()
            result = shopping.inspect_line(
                runtime, principal, chat, entry.draft.items[n - 1], n, zh
            )
            guard()
            return result
        if control:
            if (
                control.action not in {"list", "resume", "reschedule", "alternatives"}
                and ref != control.id
            ):
                raise expired()
            if control.action == "item":
                if not entry or not control.number or len(entry.draft.items) < control.number:
                    raise expired()
                return shopping.open_item(
                    runtime, principal, chat, entry.draft.items[control.number - 1], zh
                )
            if control.action == "adjust":
                if not entry or not entry.draft.shortage or not control.number or control.number > len(entry.draft.shortage.options):
                    raise expired()
                count, minutes = entry.draft.shortage.options[control.number - 1]
                request = Brief(kind="revise", sessions=count, minutes=minutes)
            if reload_preview and entry and entry.draft.tracking:
                progress("Getting a fresh quote for the original pair…", "正在复查原航班和房型…")
                return travel.resume(runtime, principal, scope, entry.draft.tracking, guard, zh)
        trip_id = previous_id(chat, voice_turn)
        retained_items = False
        replacement = None
        if request.kind == "revise" or control and control.action == "refresh":
            saved_id = (
                control.id
                if control and control.action == "reschedule"
                else ref
                if previous == "personal"
                else None
            )
            if entry and entry.brief.kind == "list" and not control:
                ids = entry.draft.summary["plans"]
                position = request.number or (1 if len(ids) == 1 else None)
                if not position or position > len(ids):
                    raise Missing("Which plan should I revise?", "要调整第几份安排？")
                saved_id = ids[position - 1]
            with self.store.connection() as db:
                if (
                    saved_id
                    and db.execute(
                        "SELECT 1 FROM personal_arrangements WHERE id=?", (saved_id,)
                    ).fetchone()
                ):
                    old = records.owned(runtime, db, principal, parent, saved_id)
                    base, replacement = amendments.source(runtime, db, old)
                elif entry and entry.brief.kind in {"trip", "meal", "project", "shopping"}:
                    base = entry.brief
                    replacement = entry.draft.replacement
                    trip_id = entry.draft.source_id
                else:
                    raise expired()
            request = amendments.merge(base, request)
            retained_items = bool(
                request.items
                and base.items == request.items
                and base.budget_hkd == request.budget_hkd
                and base.test_checkout == request.test_checkout
            )
        if request.kind == "resume":
            ident = control.id if control else None
            if not ident and request.title:
                matches = []
                with self.store.connection() as db:
                    guard(db)
                    for item in records.listing(runtime, db, principal, parent):
                        row = records.owned(runtime, db, principal, parent, item["id"])
                        destination = json.loads(row["brief"]).get("query", {}).get("destination")
                        from ..trip_planning.places import locate

                        if (
                            destination
                            and locate(request.title)[0] == locate(destination)[0]
                            or request.title == item["title"]
                        ):
                            matches.append(item["id"])
                if len(matches) == 1:
                    ident = matches[0]
                else:
                    request = Brief(kind="list")
                    previous = entry = None
            if not ident and entry and entry.brief.kind == "list":
                ids = entry.draft.summary["plans"]
                if request.number and 1 <= request.number <= len(ids):
                    ident = ids[request.number - 1]
                elif request.number is None and len(ids) == 1:
                    ident = ids[0]
            if not ident and previous == "personal" and not (entry and entry.brief.kind == "list"):
                with self.store.connection() as db:
                    if db.execute(
                        "SELECT 1 FROM personal_arrangements WHERE id=?", (ref,)
                    ).fetchone():
                        ident = ref
            if ident:
                with self.store.connection() as db:
                    row = records.owned(runtime, db, principal, parent, ident)
                    info = records.view(runtime, db, row)
                    saved = json.loads(row["brief"])
                if info["status"] not in {"todo", "in_progress", "waiting"}:
                    raise expired()
                if row["kind"] == "trip":
                    if request.alternatives or (control and control.action == "alternatives"):
                        return travel.alternatives(
                            runtime, principal, chat, saved, guard, zh, on_event
                        )
                    progress("Rechecking your original trip…", "重新核对原行程、航班和房型…")
                    return travel.resume(runtime, principal, scope, saved, guard, zh)
                if row["kind"] != "shopping":
                    return answer(info, zh)
                with self.store.connection() as db:
                    request, replacement = amendments.source(
                        runtime, db, records.owned(runtime, db, principal, parent, ident)
                    )
                request = request.model_copy(update={"title": info["title"]})
            else:
                request = Brief(kind="list")
        discard_prices = False
        if request.kind in {"meal", "project", "shopping"}:
            if opted_out(words) or (
                request.items and another_buyer(words) and not any(item.skip_defaults for item in request.items)
            ):
                request = request.model_copy(update={"skip_defaults": True})
            # A new opt-out invalidates a price derived from a previous default.
            if request.skip_defaults and entry and not entry.brief.skip_defaults:
                discard_prices = True
        facts = () if request.skip_defaults and request.kind in {"meal", "project", "shopping"} else runtime.memory.active_facts()
        if request.kind == "list":
            with self.store.connection() as db:
                plans = records.listing(runtime, db, principal, parent)
            draft = Draft(
                label("My plans", "我的安排"), summary={"plans": [r["id"] for r in plans]}
            )
        elif request.kind in {"preferences", "forget_preference"}:
            if control and control.action == "habit":
                candidates = entry.draft.summary.get("patterns", []) if entry else []
                if not control.number or control.number > len(candidates):
                    raise expired()
                with self.store.connection() as db:
                    guard(db)
                    current = patterns.suggestions(runtime, db, parent, facts)
                preference = next(
                    (p for p in current if p.body() == candidates[control.number - 1]), None
                )
                if not preference:
                    raise expired()
                request = Brief(kind="preferences", preference=preference)
            draft = preference_draft(request, facts, zh)
            if not draft.memory:
                with self.store.connection() as db:
                    guard(db)
                    values = patterns.suggestions(runtime, db, parent, facts)
                draft.summary.update(patterns=[p.body() for p in values])
        elif request.kind == "trip":
            plan = runtime.trip_plans._read(trip_id, scope)
            draft = travel.itinerary(runtime, request, scope, plan, request.number, zh, words)
            progress("Checking the travel dates…", "正在复核出发和返程前后的空档…")
            try:
                agenda.verify(runtime, principal, draft)
            except DomainError as exc:
                if exc.code not in {"PLAN_CONFLICT", "PLAN_CALENDAR_UNVERIFIED"}:
                    raise
                raise Missing(
                    "I could not confirm these dates. Please recheck your trip.",
                    "这段时间有冲突或日历未核实，请重新查这趟行程。",
                ) from None
        elif request.kind == "shopping":
            progress(
                "Checking the shopping list on Shopify…", "正在分项核对 Shopify 上的价格和库存…"
            )
            draft = shopping.shopping(
                runtime, principal, chat, request, scope, facts, zh, words, key, guard
            )
            if draft.summary.get("test_only"):
                request = request.model_copy(update={"test_checkout": True})
            if replacement:
                draft.replacement = replacement
                draft.summary.update(replacing=True)
                agenda.preserve_progress(draft, replacement)
        elif request.kind == "orders":
            progress("Verifying original receipts…", "正在向原商家核对订单和付款状态…")
            draft = Draft(
                label("Order verification", "订单核实"),
                summary={"orders": records.receipts(runtime, principal, parent, guard, words)},
            )
            note_tool(
                "plan_receipts",
                "ok" if all(r.get("verified_at") for r in draft.summary["orders"]) else "partial",
            )
        else:
            progress("Looking for time on your calendar…", "正在找空档和核对冲突…")
            request = intent.ground_dates(
                request, words, agenda.local_now(runtime, scope.timezone).date()
            )
            if request.items:
                compare = re.search(
                    r"买|買|采购|購|购物|比价|比價|查价|报价|查一下|比一比|"
                    r"\b(?:buy|price|shop|order|purchase|compare)\b",
                    words,
                    re.I,
                )
                if (not retained_items and not compare) or re.search(
                    r"不要买|别买东西|不用查价|don't shop", words, re.I
                ):
                    request = request.model_copy(update={"items": None, "budget_hkd": None})
                elif shopping.test_requested(request, words):
                    request = request.model_copy(update={"test_checkout": True})
            draft = agenda.schedule(runtime, principal, request, scope, facts, zh, replacement)
            if draft.shortage:
                # Retain only the scoped request and safe options. There is no
                # task or payment decision to approve. A revision rechecks time.
                guard()
                note_tool("plan_calendar", "partial")
                if retained_items and entry:
                    draft.items = list(entry.draft.items)
                    draft.summary = dict(entry.draft.summary)
                return adjustments(self._cache(scope, request, draft), zh)
            note_tool("plan_calendar", "ok")
            if request.items:
                guard()
                if retained_items and not re.search(
                    r"重新比价|重查价格|刷新报价|重新查价|重新选商品|reprice|compare again|refresh prices",
                    words,
                    re.I,
                ):
                    prices = shopping.unchanged(runtime, principal, chat, None if discard_prices else entry, request, facts, zh)
                    shopping.include_items(draft, prices, zh)
                else:
                    progress(
                        "Checking the requested items on Shopify…",
                        "已选出可用时段，再核对所需商品和预算…",
                    )
                    queries = request.model_copy(update={"steps": None, "day": None, "at": None})
                    prices = shopping.shopping(
                        runtime, principal, chat, queries, scope, facts, zh, words, key, guard
                    )
                    shopping.include_items(draft, prices, zh)
                    if prices.summary.get("test_only"):
                        request = request.model_copy(update={"test_checkout": True})
        guard()
        entry = self._cache(scope, request, draft)
        card = self.card(entry, principal, zh)
        guard()
        return answer(card, zh)

    def decide(self, principal, ident, choice, key):
        return decisions.decide(self, principal, ident, choice, key)

    def tick(self):
        self._entry(None)
        tracking.advance(self.runtime)
