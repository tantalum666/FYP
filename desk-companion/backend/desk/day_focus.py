"""Give one practical next action. Read the user's own day, never accept an action."""

from datetime import UTC, datetime, timedelta
import re
import unicodedata
from zoneinfo import ZoneInfo

from .calendar import is_busy
from .hkd import read_count
from .next_step import asks_next_step
from .tasks import priority_order

_ASK = re.compile(
    r"(?:(?:请|請)?(?:帮我|幫我)?(?:看看|看一下|想想|梳理一下|理一理|说说|說說)?)?"
    r"(?:(?:我|今天|今日|现在|現在|接下来|接下來|手头|手頭|的事|最|应该|應該|该|該|需要|要|可以|能|建议|你建议|你觉得)){0,6}"
    r"(?:(?:先|优先|優先)(?:做|忙|处理|處理|干|幹|搞定)(?:点|點)?(?:什么|什麼|啥|哪(?:一)?(?:项|項|件)(?:事)?)|"
    r"有什么(?:要紧|优先)(?:的)?(?:事)?|最(?:要紧|紧急|重要)的(?:事)?是(?:什么|哪件)|"
    r"从哪(?:里|件事)开始|(?:今日|今天)简报)(?:好|呢|啊|吗|吧)?"
    r"|(?:what(?:'s| is) (?:my )?(?:(?:top )?priority|most urgent)(?: today| right now)?|"
    r"what (?:do i|should i|can i) (?:do|work on|tackle|focus on) (?:first|next)(?: today| right now)?|"
    r"(?:give me )?my (?:daily|morning) brief(?:ing)?)"
)
_SPAN = re.compile(
    r"(?:那|不过|可是|其实|实际)?(?:我)?(?:现在|今天|只有|只有这|还剩|就剩|只剩|最多|有|只空出|空出|就|只给我|改成|大概){1,4}"
    r"(?:([0-9一二三四五六七八九十两兩百零〇]{1,6})\s*分(?:钟|鐘)|(半小时|半小時|一刻钟|一刻鐘))(?:左右|了|空档)?(?:呢|吧)?"
    r"|(?:i (?:only )?have|i've got) (?:only )?(\d{1,3}) min(?:ute)?s?\b(?: left)?"
)


def intent(message, chat):
    """Shortcuts require a complete standalone question or a direct follow-up."""
    if asks_next_step(message):
        return None
    normalized = unicodedata.normalize("NFKC", message).strip().casefold().replace("’", "'")
    parts = [v.strip() for v in re.split(r"[,。.!?\n]+", normalized) if v.strip()]
    # Speech often arrives with no punctuation between the constraint and
    # question. Both parts still have to match in full, in either order.
    if len(parts) == 1 and len(parts[0]) <= 100:
        for prefix, suffix in ((_SPAN, _ASK), (_ASK, _SPAN)):
            match = prefix.match(parts[0])
            if match and suffix.fullmatch(rest := parts[0][match.end():].strip()):
                parts = [match[0], rest]
                break
    if not 1 <= len(parts) <= 2:
        return None
    question = False
    minutes = None
    for part in parts:
        if _ASK.fullmatch(part) and not question:
            question = True
        elif (span := _SPAN.fullmatch(part)) and minutes is None:
            minutes = (30 if span[2].startswith("半") else 15) if span[2] else read_count(span[1] or span[3])
            if not minutes or minutes > 240:
                return None
        else:
            return None
    previous = chat and chat.items and chat.items[-1].get("day_focus")
    if question or (previous and minutes):
        return minutes or 0
    return None


def request_window(message, chat, now):
    prior = chat.items[-1].get("day_focus") if chat and chat.items else None
    if isinstance(prior, dict) and re.fullmatch(
        r"(?:(?:再|重新)(?:查|核对|看看)(?:一下)?(?:今天的安排)?|recheck today['’]s priorities)[。.!！]?",
        message.strip(), re.I,
    ):
        return prior["minutes"], prior.get("until")
    minutes = intent(message, chat)
    until = (_first_minute(now) + timedelta(minutes=minutes)).isoformat() if minutes else None
    return minutes, until


def _first_minute(now):
    now = now.astimezone(UTC)
    rounded = now.replace(second=0, microsecond=0)
    return rounded + timedelta(minutes=int(rounded < now))


def _slot(now, end, busy, minutes):
    """Calculate on the UTC timeline, including overlapping and overnight events."""
    cursor = _first_minute(now)
    first = None
    for start, stop in sorted(busy) + [(end, end)]:
        if start > cursor:
            available = int((min(end, start) - cursor).total_seconds() // 60)
            if available >= minutes:
                return cursor, minutes
            if not first and available >= min(5, minutes):
                first = (cursor, available)
        cursor = max(cursor, stop)
        if cursor >= end:
            break
    return first


def _time(value, zone):
    return value.astimezone(zone).strftime("%H:%M")


def _brief(value):
    text = " ".join(str(value or "").split())
    return text if len(text) <= 72 else text[:71] + "…"


def select(bounds, tasks, occurrences, minutes, *, google="not_checked", remote=()):
    """Return the same bounded priority and next step to the UI and the read tool."""
    zone = ZoneInfo(bounds["timezone"])
    now = datetime.fromisoformat(bounds["now"]).astimezone(UTC)
    end = bounds["today_end"].astimezone(UTC)
    spans = list(remote)
    meetings = []
    for event in occurrences:
        if event.get("origin") == "sample" or not is_busy(event):
            continue
        start, stop = (datetime.fromisoformat(event[k]).astimezone(UTC) for k in ("start", "end"))
        if stop <= now:
            continue
        spans.append((start, stop))
        meetings.append((start, event))
    next_event = None
    if meetings:
        start, event = min(meetings, key=lambda row: row[0])
        next_event = dict(
            title="" if event.get("redacted") else _brief(event["title"]),
            time=_time(start, zone),
            ongoing=start <= now,
        )

    active = [task for task in tasks if not task.get("redacted")]

    available = sorted((task for task in active if task["status"] != "waiting"), key=priority_order)
    waiting = sorted((task for task in active if task["status"] == "waiting"), key=priority_order)
    primary = available[0] if available else None
    result = dict(google=google, timezone=zone.key, as_of=now.isoformat(), next_event=next_event)
    if primary:
        due = datetime.fromisoformat(primary["due_at"]) if primary.get("due_at") else None
        limit = min(end, due) if due and due > now else end
        result["primary"] = {
            "id": primary["id"],
            "title": _brief(primary["title"]),
            "next_step": _brief(primary.get("next_step")),
            "overdue": bool(due and due <= now),
            "due": _time(due, zone) if due and due < end else None,
        }
        if primary.get("checklist_done"):
            result["primary"]["checklist_done"] = True
        elif google in {"checked", "not_connected"}:
            if bounds.get("only_now"):
                limit = min(limit, _first_minute(now) + timedelta(minutes=minutes))
            block = _slot(now, limit, spans, minutes)
            if block:
                start, length = block
                result["slot"] = dict(
                    start=_time(start, zone),
                    minutes=length,
                    end=_time(start + timedelta(minutes=length), zone),
                )
    if waiting:
        task = waiting[0]
        result["waiting"] = {
            "id": task["id"],
            "title": _brief(task["title"]),
            "for": _brief(task.get("waiting_for")),
        }
    return result


def answer(runtime, payload, principal, minutes, key, *, until=None):
    from .commerce_review import language_for
    from .tool_policy import execute_tool

    zh = language_for(payload.message, payload.language) == "zh"
    runtime.personal_context.require_visible(principal)
    base = {"mode": "local_rules", "kind": "day_focus", "saved": False}
    if until:
        left = datetime.fromisoformat(until) - _first_minute(runtime.store.clock())
        minutes = min(minutes, int(left.total_seconds() // 60))
        if minutes <= 0:
            return {**base, "message": (
                "刚才这段时间已经结束了。你现在还有多少时间？"
                if zh else "That time window has ended. How much time do you have now?"
            )}
    result = execute_tool(
        runtime,
        "plate_summary",
        {"window": "today", "focus_minutes": minutes or None},
        key,
        scope=key,
        allow_memory=True,
        principal=principal,
        language=payload.language,
        channel="text",
    )
    runtime.personal_context.require_visible(principal)
    focus = result.get("focus")
    if not focus or result.get("error"):
        return {
            **base,
            "message": (
                "还没核实今天的安排，请稍后重试。"
                if zh
                else "I couldn't check today's agenda. Please try again."
            ),
        }
    lines = []
    # Show a navigation hint only for mail already projected to this owner's
    # task. Do not put message content, addresses or reply handles in chat.
    eligible = {t["id"] for t in result["tasks"] if not t.get("redacted")}
    mail = next(
        (
            row
            for row in runtime.mail_replies.reminders(principal)["reminders"]
            if row["task_id"] in eligible
        ),
        None,
    )
    if mail:
        focus["mail"] = {"id": mail["task_id"], "title": _brief(mail["task_title"])}
    runtime.personal_context.require_visible(principal)
    first, waiting, meeting = (focus.get(k) for k in ("primary", "waiting", "next_event"))
    if until and focus.get("slot"):
        # The external calendar read itself may have crossed a minute boundary.
        start = _first_minute(datetime.fromisoformat(focus["as_of"]))
        if start + timedelta(minutes=minutes) > datetime.fromisoformat(until):
            focus.pop("slot")
    if first:
        title = first["title"]
        line = f"先做「{title}」" if zh else f"Start with “{title}”"
        if first["overdue"]:
            line += "，这件事已过期" if zh else ", which is overdue"
        elif first["due"]:
            line += f"，{first['due']} 到期" if zh else f", due at {first['due']}"
        line += "。" if zh else "."
        if first["next_step"]:
            line += f"下一步，{first['next_step']}。" if zh else f" Next, {first['next_step']}."
        elif first.get("checklist_done"):
            line += ("清单已经全部勾选，可以核对后标记完成。" if zh
                     else " Every step is checked. Review the task before marking it complete.")
        lines.append(line)
    if meeting and meeting["title"]:
        if meeting["ongoing"]:
            lines.append(
                f"「{meeting['title']}」正在进行。"
                if zh
                else f"“{meeting['title']}” is in progress."
            )
        else:
            lines.append(
                f"{meeting['time']} 有「{meeting['title']}」。"
                if zh
                else f"{meeting['title']} starts at {meeting['time']}."
            )
    if waiting and not (mail and waiting["id"] == mail["task_id"]):
        lines.append(
            (
                f"「{waiting['title']}」还在等{waiting['for']}。"
                if zh
                else f"“{waiting['title']}” is waiting for {waiting['for']}."
            )
        )
    if mail:
        title = focus["mail"]["title"]
        lines.append(
            f"「{title}」有新回复，先核对原信。" if zh else f"Check the new reply for “{title}”."
        )
    if not first and not lines:
        lines.append(
            "今天的清单里没有待处理事项。" if zh else "Nothing is pending on today's list."
        )
    return {**base, "message": "\n".join(lines), "day_focus": focus}
