"""Minimal conversation cards. No merchant controls, identifiers or private data in model replies."""

from datetime import timedelta

from ..calendar import iso
from ..trip_planning.presentation import money
from .agenda import Draft, Missing
from .preferences import LABELS, Preference, confirmed
from .tracking import session_until


def preference_draft(brief, facts, zh):
    def say(en, cn):
        return cn if zh else en

    groups = confirmed(facts)
    title = say("My preferences", "我的偏好")
    if (
        not brief.preference
        or not brief.preference.defaults()
        and brief.kind != "forget_preference"
    ):
        rows = [
            {"category": k, "body": fact["body"], "conflict": len(pairs) > 1}
            for k, pairs in groups.items()
            for fact, _ in pairs
        ]
        return Draft(title, summary={"preferences": rows})
    category = brief.preference.category
    rows = groups.get(category, [])
    if len(rows) > 1:
        raise Missing(
            "Conflicting defaults. Please resolve them in Memory first.",
            "记忆里有多份同类偏好，请先在「记忆」里核对。",
        )
    prior, values = (rows[0][0], rows[0][1].defaults()) if rows else (None, {})
    deleting = brief.kind == "forget_preference"
    if deleting and not prior:
        raise Missing("There is no saved preference for that category.", "还没保存这类偏好。")
    values.update(brief.preference.defaults())
    after = None if deleting else Preference(category=category, **values).body()
    change = {
        "before": prior["body"] if prior else None,
        "after": after,
        "id": prior["id"] if prior else None,
        "version": prior["version"] if prior else None,
    }
    return Draft(LABELS[category][0 if zh else 1] + say(" preferences", "偏好"), memory=change)


def preview(runtime, entry, zh):
    d, q = entry.draft, entry.brief
    card = {
        "id": entry.id,
        "title": d.title,
        "kind": q.kind,
        "stage": "draft" if d.task or d.memory else "read",
        "expires": iso(entry.deadline),
        "timezone": entry.scope.timezone,
        "google": d.google,
        "applied": d.applied,
        "notes": d.notes,
        "items": d.items,
        **d.summary,
    }
    if d.memory:
        card.update(change={k: d.memory[k] for k in ("before", "after")})
        card["category"] = q.preference.category
    if d.task:
        prefs = runtime.data.preferences()
        card.update(
            steps=[s.model_dump() for s in d.task.steps],
            due=d.task.due_local,
            events=[
                e.model_dump(
                    mode="json",
                    include={
                        "title",
                        "start_local",
                        "end_local",
                        "notes",
                        "busy",
                        "timezone",
                        "reminder_minutes",
                        "location",
                    },
                )
                for e in d.events
            ],
            calendar=bool(d.events and (card.get("keep_calendar") or q.calendar is not False)),
            reminders=q.prep_minutes != 0,
            check_in=d.task.check_in_local,
            proactive=prefs["proactivity"] != "off",
        )
        for field in ("check_in", "due"):
            if card[field]:
                card[field] = card[field].isoformat(timespec="minutes")
        if d.tracking:
            with runtime.store.connection() as db:
                until = session_until(runtime, db, entry.scope.owner, d.tracking)
            card.update(
                watch=bool(q.watch and card["proactive"]),
                watch_until=iso(until),
                extended_until=iso(d.extended_until) if d.extended_until else None,
                watch_minutes=30,
                starts_soon=until <= runtime.store.clock() + timedelta(minutes=30),
            )
    return card


def message(card, zh):
    def say(en, cn):
        return cn if zh else en

    kind = card["kind"]
    if card["stage"] == "saved":
        return say(
            "This plan is saved. Here is the current task.",
            "这份安排已保存，下面是待办的最新状态。",
        )
    if kind == "list":
        rows = card["plans"]
        if not rows:
            return say("There are no open saved plans.", "目前没有进行中的安排。")
        changes = [
            r for r in rows if r.get("observation") and r["observation"]["state"] == "conflict"
        ]
        if changes:
            return say(
                "The last check found a calendar conflict. Review the dates before booking.",
                "上次核对发现有行程和日历冲突，预订前需要调整时间。",
            )
        return say(f"You have {len(rows)} active plans.", f"有 {len(rows)} 份安排正在进行。")
    if kind == "orders":
        count = sum(bool(item.get("verified_at")) for item in card["orders"])
        if not card["orders"]:
            return say(
                "No submitted order was found for this login and task.",
                "本次登录和当前任务下没有找到已提交的订单。",
            )
        return say(
            f"I verified {count} of {len(card['orders'])} recent receipts. See the payment status separately.",
            f"最近 {len(card['orders'])} 笔记录中，有 {count} 笔重新核实了回执。付款状态逐单列出。",
        )
    if kind in {"preferences", "forget_preference"}:
        if card.get("change"):
            return (
                say("Review what will be forgotten.", "确认后会删除下面这组偏好。")
                if kind == "forget_preference"
                else say(
                    "Review the defaults before saving. A one-time request will override them.",
                    "确认后会按这些偏好安排。临时提出的要求会优先。",
                )
            )
        return say(
            "These are the defaults I can apply. Tell me what to change or forget.",
            "这些是能直接用来做安排的偏好。可以告诉我要修改或删除哪一项。",
        )
    if kind == "trip":
        return say(
            "I've prepared your checklist and a tentative calendar note. No booking or payment.",
            "出发前要做的事和暂定日程已经列好。尚未预订或付款。",
        )
    if kind == "shopping":
        total = money(card["subtotal_minor"])
        if not card["complete"]:
            return say(
                "I couldn't verify every price. Check the missing items before deciding.",
                "还有商品没核实到港币报价，暂时算不出整单总价。",
            )
        if card["over"]:
            return say(
                f"Even the lowest subtotal is {total}, over budget before delivery and tax.",
                f"这批最低小计 {total}，还没算运费和税费就已超预算。",
            )
        return say(
            f"The items total {total} before delivery and tax. Nothing ordered.",
            f"商品合计 {total}，未计运费和税费，尚未下单。",
        )
    date = card["events"][0]["start_local"]
    when = (
        f"{int(date[5:7])} 月 {int(date[8:10])} 日 {date[11:16]}"
        if zh
        else date[:16].replace("T", " ")
    )
    shopping = ""
    if card.get("items"):
        if not card.get("complete"):
            shopping = say(" Some items need a price check.", "有些商品还没查到报价。")
        else:
            total = money(card["subtotal_minor"])
            shopping = say(
                f" Items cost {total} before shipping and taxes.",
                f"另有所需商品小计 {total}，未计运费和税费。",
            )
            if card.get("over"):
                shopping += say(" Over budget.", "已超预算。")
    if kind == "meal":
        if card.get("alternative"):
            return (
                say(
                    f"There is a conflict. {when} is a free alternative. Nothing reserved.",
                    f"原时间有冲突，{when} 有空，先作为聚餐备选。尚未订位。",
                )
                + shopping
            )
        return (
            say(
                f"Your calendar is clear at {when}. Please confirm before I add anything.",
                f"你的日历在 {when} 有空。这是聚餐备选时间，确认后再记入日历。",
            )
            + shopping
        )
    n = len(card["events"])
    return (
        say(
            f"I found {n} work blocks, starting {when}. Please review the schedule.",
            f"找到了 {n} 段准备时间，第一次在 {when}。确认后再写入日历。",
        )
        + shopping
    )
