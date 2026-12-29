"""Recognize a standalone weather question about one explicit destination; other requests keep the normal model route."""

import re
import unicodedata

from .tool_policy import execute_tool
from .weather_chinese import parse_chinese

EN_QUESTION = re.compile(
    r"(?:(?:please\s+)?(?:can you\s+)?(?:check|tell me|show me)\s+|"
    r"(?:what(?:'s| is)|how(?:'s| is))\s+)?(?:the\s+)?"
    r"(?:weather(?:\s+forecast)?|forecast)(?:\s+like)?\s+(?:in|for|at)\s+"
    r"|will it (?:rain|snow)\s+(?:in|at)\s+",
    re.I,
)
RELATIVE = {
    "today": "today",
    "tomorrow": "tomorrow",
    "the day after tomorrow": "day_after_tomorrow",
    "今天": "today",
    "今日": "today",
    "明天": "tomorrow",
    "后天": "day_after_tomorrow",
}
# Do not send an unparsed second intent, private context reference or arbitrary sentence as a place name.
COMPOUND = re.compile(
    r"然后|再帮|顺便|以及|并且|还是|或者|相比|比较|根据|我的|图片|截图|画面|照片|邮件|邮箱|收件箱|目的地|日历|日程|\b(?:and|or|compare|my|if|with|where|please|because|inbox|email|calendar)\b",
    re.I,
)
EN_NUMBERS = "one two three four five six seven eight nine".split()
EN_RANGE = re.compile(
    r"(?:,\s*|\s+)(?:(?:for|over)\s+)?(?:the\s+)?(?:next\s+|coming\s+)?"
    r"([1-9]|one|two|three|four|five|six|seven|eight|nine)\s+days?$",
    re.I,
)
UNPARSED_TIME = re.compile(
    r"下周|上周|星期|下星期|周[一二三四五六日]|未来|过去|[0-9零一二两三四五六七八九十百]+天|(?:晚上|早上|下午)|\b(?:next|last|week|weeks|days?|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|morning|afternoon|evening)\b",
    re.I,
)
PLACE = re.compile(r"[\w\s.,'’ʻ‘()\-]{1,90}", re.UNICODE)
DATE = r"\d{4}-\d{2}-\d{2}"


def _follow_weather(text, previous):
    """Only an immediately preceding weather read can lend a public location."""
    if not previous or not previous.get("location"):
        return None
    if previous.get("_retry_weather") and re.fullmatch(
        r"(?:那|帮我|麻烦|请)?(?:再试(?:试|一次|一下)?|重试|再查(?:一次|一下)|重新查(?:一下)?)(?:吧|呢)?"
        r"|(?:please )?(?:try again|retry|check again)(?: please)?", text, re.I,
    ):
        return {k: v for k, v in previous.items() if k != "_retry_weather"}
    when = re.fullmatch(
        r"(?:(?:and|how about|what about|for) )?(today|tomorrow|the day after tomorrow)",
        text, re.I,
    )
    if when:
        return {
            **{k: v for k, v in previous.items() if k in {"location", "country_code"}},
            "period": "today", "language": "en", "start_date": RELATIVE[when[1].lower()], "days": 1,
        }
    return None


def direct_query(message, previous=None):
    text = unicodedata.normalize("NFKC", message).strip().rstrip("。?？!！.").strip()
    if not text or len(text) > 160:
        return None
    if follow := _follow_weather(text, previous):
        return follow
    count = None
    if re.search(r"[\u3400-\u9fff]", text) and not EN_QUESTION.match(text):
        return parse_chinese(text, previous)
    match = EN_QUESTION.match(text.replace("’", "'"))
    if not match:
        return None
    language, place = "en", text[match.end() :].strip()
    span = EN_RANGE.search(place)
    if span:
        value = span[1].lower()
        count = int(value) if value.isdigit() else EN_NUMBERS.index(value) + 1
        place = place[: span.start()].strip()
    day = re.search(rf"\s+(the day after tomorrow|tomorrow|today|{DATE})$", place, flags=re.I)
    if day:
        place = place[: day.start()].strip()
    if (
        not PLACE.fullmatch(place)
        or COMPOUND.search(place)
        or UNPARSED_TIME.search(place)
        or re.search(r"[\u3400-\u9fff]{2,}[和与][\u3400-\u9fff]{2,}", place)
    ):
        return None
    if place.casefold() in {
        "here",
        "my location",
        "near me",
        "附近",
        "这里",
        "本地",
        "当地",
        "我这边",
    }:
        return None
    args = {"location": place, "language": language, "period": "today"}
    if count:
        args.update(period="forecast", start_date="today", days=count)
    if day:
        value = day[1].lower()
        args.update(start_date=RELATIVE.get(value, value), days=count or 1)
    return args


def answer_city_weather(runtime, payload, key, *, previous=None, on_event=None):
    args = direct_query(payload.message, previous)
    if args is None:
        return None
    if on_event:
        on_event({"type": "tool", "phase": "started", "tool": "weather_query"})
    result = execute_tool(
        runtime, "weather_query", args, key, scope=key, language=args["language"], channel="text"
    )
    if on_event:
        on_event(
            {
                "type": "tool",
                "phase": "finished",
                "tool": "weather_query",
                "outcome": result.get("error") or result.get("status") or "ok",
                "saved": False,
            }
        )
    message = result.get("summary") or (
        "暂时无法取得该地点的天气资料。"
        if args["language"] == "zh"
        else "I couldn't retrieve weather for that location."
    )
    reply = {"mode": "local_rules", "kind": "reply", "message": message}
    if result.get("available"):
        reply["_weather_query"] = args
    if failure := result.get("source_failure"):
        # Keep the location-free reason on this exact operation, including receipt replay.
        reply["weather_source_failure"] = failure
        reply["_weather_query"] = {**args, "_retry_weather": True}
    return reply
