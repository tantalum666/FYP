"""Read-only calendar deadlines and owner briefing counts from the ordinary task list."""

from datetime import datetime, timedelta
from .calendar import iso


def deadlines(tasks, begin, end):
    first, stop = iso(begin), iso(end)
    rows = [
        {
            "task_id": t["id"],
            "title": t["title"],
            "due_at": t["due_at"],
            "is_sample": bool(t["is_sample"]),
            "visibility": t["visibility"],
        }
        for t in tasks
        if t["due_at"] and first <= t["due_at"] < stop
    ]
    return sorted(rows, key=lambda row: (row["due_at"], row["task_id"]))


def brief(visible, now, events, *, morning):
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day = deadlines(visible, start, start + timedelta(days=1))
    overdue = sum(bool(t["due_at"] and t["due_at"] < iso(start)) for t in visible)
    examples = sum(bool(t.get("is_sample")) for t in visible)
    waiting = sum(t["status"] == "waiting" for t in visible)
    future = (t for t in visible if t["due_at"] and t["due_at"] >= iso(now))
    upcoming = min(future, key=lambda t: (t["due_at"], t["id"]), default=None)
    n = len(visible)
    count = f"{n} open {'task' if n == 1 else 'tasks'}"
    en = [
        count
        + (
            f", including {examples} {'example' if examples == 1 else 'examples'}."
            if examples
            else "."
        )
    ]
    examples_zh = (
        "均为示例"
        if examples and n == examples
        else f"（含 {examples} 项示例）"
        if examples
        else ""
    )
    zh = [f"共 {n} 项未完成待办{examples_zh}。"]
    if morning:
        en.insert(
            0,
            f"{events} calendar {'event' if events == 1 else 'events'} and {len(day)} task {'deadline' if len(day) == 1 else 'deadlines'} today.",
        )
        zh.insert(
            0,
            f"今天有 {events} 项日程、{len(day)} 项待办到期。"
            if events or day
            else "今天没有日程或到期的待办。",
        )
    if overdue:
        en.append(f"{overdue} overdue from earlier days.")
        zh.append(f"此前有 {overdue} 项已过期。")
    if waiting:
        en.append(f"{waiting} waiting.")
        zh.append(f"{waiting} 项等待中。")
    if upcoming:
        local = datetime.fromisoformat(upcoming["due_at"]).astimezone(now.tzinfo)
        en.append(f"Next deadline {local:%d %b, %H:%M}.")
        zh.append(f"下次到期时间是 {local.month} 月 {local.day} 日 {local:%H:%M}。")
    return {"summary_en": " ".join(en), "summary_zh": "".join(zh)}, upcoming
