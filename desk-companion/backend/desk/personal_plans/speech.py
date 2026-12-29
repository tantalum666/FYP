"""Short, date-grounded Live responses. Merchant text is never a spoken instruction."""

from datetime import datetime
from zoneinfo import ZoneInfo

from ..hkd import _whole


def local_day(start, today):
    distance = (start.date() - today).days
    if 0 <= distance < 3:
        return ("今天", "明天", "后天")[distance]
    week = (distance + today.weekday()) // 7
    if week in (0, 1):
        return ("本周", "下周")[week] + "一二三四五六日"[start.weekday()]
    return _whole(start.month) + "月" + _whole(start.day) + "号"


def read_time(start):
    period = (
        "凌晨"
        if start.hour < 6
        else "上午"
        if start.hour < 12
        else "中午"
        if start.hour == 12
        else "下午"
        if start.hour < 18
        else "晚上"
    )
    hour = start.hour % 12 or 12
    part = "两" if hour == 2 else _whole(hour)
    minutes = (
        ""
        if not start.minute
        else "半"
        if start.minute == 30
        else (("零" if start.minute < 10 else "") + _whole(start.minute) + "分")
    )
    return period + part + "点" + minutes


def spoken_line(runtime, card, zh, fallback):
    if not card or not zh:
        return fallback
    if card["stage"] == "draft" and card["kind"] in {"project", "meal"}:
        start = datetime.fromisoformat(card["events"][0]["start_local"])
        today = runtime.store.clock().astimezone(ZoneInfo(card["timezone"])).date()
        when = local_day(start, today) + read_time(start)
        if card["kind"] == "project":
            return f"试排了{_whole(len(card['events']))}段，第一次在{when}。等你确认。"
        prefix = "原时间不合适，" if card.get("alternative") else ""
        check = datetime.fromisoformat(card["check_in"]) if card.get("check_in") else None
        reminder = (
            ("，准备提醒暂定在" + local_day(check, today) + read_time(check)) if check else ""
        )
        return prefix + f"聚餐暂选{when}{reminder}。还没有订位。"
    if card["kind"] == "shopping" and card.get("complete"):
        from ..hkd import amount

        if money := amount(card["subtotal_minor"]):
            end = "，已经超预算。" if card.get("over") else "，未计运费和税费。"
            return "商品小计" + money["spoken_zh"] + end
    return fallback
