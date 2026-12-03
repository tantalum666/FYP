"""Extract the subject, place and local time independently from a single weather request."""

import re

from .weather_city_index import city_matches, qualified_city, territory_codes, name_key
from .weather_places import HK_NAMES, simplified

SUBJECT = re.compile(
    r"天气(?:预报|情况)?|气温|降(?:水|雨)(?:概率|几率|量)?|"
    r"(?:会不会|会|下不下|有没有|有没|有无|有)(?:下)?(?:雨|雪)|下[雨雪]|会冷吗|会热吗|冷不冷|热不热"
)
DIGITS = "一二三四五六七八九"
SPAN = re.compile(
    r"(?<![0-9零一二两三四五六七八九十百])(?:接下来|未来|今后|往后)?"
    r"(?:([1-9一二两三四五六七八九])天|一(?:个星期|周|个礼拜))"
)
DAY = re.compile(r"(?:从)?(今天|今日|明天|明日|后天|\d{4}-\d{2}-\d{2})(?:开始|起)?")
DAYS = {
    "今天": "today",
    "今日": "today",
    "明天": "tomorrow",
    "明日": "tomorrow",
    "后天": "day_after_tomorrow",
}
# Strip address and question words only from the edges of a remaining phrase.
# Internal characters in names such as 大理 and 和田 stay part of the place.
PREFIX = re.compile(
    r"^(?:麻烦你|能不能|能否|可不可以|可以|请帮忙|请问|请|麻烦|帮我|帮忙|给我|替我|你帮我|我想知道|"
    r"想看看|想知道|你觉得|跟我说说|能帮我|我想查|告诉我|查一查|看一看|看一下|查一下|查查|看看|查询|查|看|一下|怎么样|怎样|如何|"
    r"那就|那要是|那么|换成|换到|改成|改查|换个地方|那在|在|的)+"
)
SUFFIX = re.compile(
    r"(?:怎么样|怎样|如何|是多少|多少度|是多少度|有多高|高不高|多少|呢|吗|啊|呀|吧|的|一下)+$"
)
PUNCT = re.compile(r"[,，、。！？!?；;：:]+")
UNSUPPORTED = re.compile(
    r"比较|对比|相比|然后|顺便|再帮|再查|以及|并且|或者|还是|如果|因为|帮我发|提醒|订票|购买|预订|解释|为什么|是什么|什么意思|"
    r"我的|图片|截图|画面|照片|邮件|邮箱|收件箱|日历|日程|目的地|那里|那边|这里|附近|当地|本地|"
    r"上周|下周|上星期|星期|周[一二三四五六日]|未来|过去|明晚|今晚|早上|晚上|下午|小时|昨天|"
    r"[零一二两三四五六七八九十百0-9]+天|[\[\]{}@:/=<>]"
)
PLACE = re.compile(r"[\w\s.'’ʻ‘()·\-]{1,90}")
# A leftover conversational fragment is not a geocoding query. Known names can
# legitimately contain these characters (for instance 维也纳/那霸).
CLAUSE = re.compile(r"的|那|要|想|[我你]|听说|感觉|觉得|[呢吗啊呀吧]|一下|还有")
COORDS = re.compile(r"[+-]?\d+(?:\.\d+)?\s*,\s*[+-]?\d+(?:\.\d+)?")


def _phrase(part):
    part = part.strip()
    part = PREFIX.sub("", part).strip()
    return SUFFIX.sub("", part).strip()


def parse_chinese(message, previous=None):
    text = simplified(message)
    if not re.search(r"[\u3400-\u9fff]", text):
        return None
    subjects = list(SUBJECT.finditer(text))
    if not subjects and not previous:
        return None
    remaining = SUBJECT.sub("|", text)
    spans = list(SPAN.finditer(remaining))
    if len(spans) > 1:
        return None
    count = None
    if spans:
        value = (spans[0][1] or "七").replace("两", "二")
        count = int(value) if value.isascii() else DIGITS.index(value) + 1
        remaining = SPAN.sub("|", remaining)
    days = list(DAY.finditer(remaining))
    if len(days) > 1:
        return None
    day = DAYS.get(days[0][1], days[0][1]) if days else None
    remaining = DAY.sub("|", remaining)
    if UNSUPPORTED.search(remaining):
        return None
    # A comma between two numbers is a coordinate, not a clause separator.
    coordinate = COORDS.search(remaining)
    if coordinate:
        remaining = remaining[: coordinate.start()] + " ＠ " + remaining[coordinate.end() :]
    parts = [_phrase(part) for part in PUNCT.sub("|", remaining).split("|")]
    parts = [part for part in parts if part and part not in {"那", "那就", "那么"}]
    country = None
    if len(parts) == 2:
        qualifiers = [
            (i, territory_codes()[name_key(part)])
            for i, part in enumerate(parts)
            if name_key(part) in territory_codes()
        ]
        if len(qualifiers) == 1:
            index, country = qualifiers[0]
            parts.pop(index)
    if not subjects and parts:
        # A bare place change only belongs to the directly preceding weather turn.
        first = parts[0]
        if (
            first.startswith("那")
            and (text.endswith(("呢", "吗")) or "换" in first)
            and not city_matches(first)
        ):
            parts[0] = _phrase(first[1:])
    if coordinate:
        if parts != ["＠"]:
            return None
        place = coordinate.group()
    elif not parts:
        place = (previous or {}).get("location")
    elif len(parts) == 1:
        place = parts[0]
        if not PLACE.fullmatch(place) or re.search(
            r"[\u3400-\u9fff]{2,}[和与][\u3400-\u9fff]{2,}", place
        ):
            return None
    else:
        # Keep interpretation of multiple places or independent clauses with Sessions.
        return None
    if not place or (not subjects and not day and not count and not parts):
        return None
    if not parts and previous:
        country = previous.get("country_code")
    if place.casefold() not in HK_NAMES and not coordinate:
        place, country = qualified_city(place, country)
    if parts and not coordinate and place.casefold() not in HK_NAMES:
        if (not subjects or CLAUSE.search(place)) and not city_matches(place):
            # Give the whole utterance to the normal language model, without sending
            # an unparsed sentence to a third-party geocoder.
            return None
    changing_place = text.startswith(("那", "换", "改查"))
    carry = previous if not subjects or not parts or changing_place else None
    args = {"language": "zh", "location": place, "period": "today"}
    if country:
        args["country_code"] = country
    if carry and not day and not count:
        args.update({k: v for k, v in carry.items() if k in {"period", "days", "start_date"}})
    if count or day:
        args.update(
            period="forecast" if count else "today", start_date=day or "today", days=count or 1
        )
    return args
