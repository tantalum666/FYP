"""Resolve explicit chat itinerary fields before involving the language model.

Only a fully understood request enters this path. The result is an unpriced
supplier search, never an approval, an offer selection or a payment.
"""

import calendar
from datetime import date, timedelta
import re
import unicodedata

from .market_search import MarketFlightRequest, test_mode_continuation
from .timetable import departure_day, known_airport


# City names cover all listed airports; an airport name narrows the query.
_PLACES = {
    "香港国际机场|香港國際機場|香港机场|香港機場|香港|Hong Kong": ["HKG"],
    "东京羽田|東京羽田|羽田|Haneda": ["HND"],
    "东京成田|東京成田|成田|Narita": ["NRT"],
    "东京|東京|Tokyo": ["HND", "NRT"],
    "北京首都|首都机场|首都機場|Beijing Capital": ["PEK"],
    "北京大兴|北京大興|大兴|大興|Beijing Daxing": ["PKX"],
    "北京|Beijing": ["PEK", "PKX"],
    "上海浦东|上海浦東|浦东|浦東|Pudong": ["PVG"],
    "上海虹桥|上海虹橋|虹桥|虹橋|Hongqiao": ["SHA"],
    "上海|Shanghai": ["SHA", "PVG"],
    "桃园|桃園|台北桃园|台北桃園|Taoyuan": ["TPE"],
    "台北松山|台北松山機場|松山机场|松山機場": ["TSA"],
    "台北|臺北|Taipei": ["TPE", "TSA"],
    "仁川|Incheon": ["ICN"], "金浦|Gimpo": ["GMP"],
    "首尔|首爾|Seoul": ["ICN", "GMP"], "大阪关西|大阪關西|关西|關西|Kansai": ["KIX"],
    "伊丹|Itami": ["ITM"], "大阪|Osaka": ["KIX", "ITM"],
    "樟宜|新加坡|Singapore|Changi": ["SIN"], "广州|廣州|Guangzhou": ["CAN"],
    "深圳|Shenzhen": ["SZX"], "澳门|澳門|Macau": ["MFM"],
}
_ALIASES = {name.casefold(): codes for names, codes in _PLACES.items() for name in names.split("|")}
_NAMED = "|".join(map(re.escape, sorted(_ALIASES, key=len, reverse=True)))
_PLACE = rf"({_NAMED}|(?<![a-z])[a-z]{{3}}(?![a-z]))(?:国际机场|國際機場|机场|機場|\s+airport)?"
_ROUTE = re.compile(rf"(?:从|從|\bfrom\s+)?\s*{_PLACE}\s*(?:出[发發])?\s*(?:[飞飛]往|[飞飛]到|[飞飛]去|前往|去|到|至|往|[飞飛]|→|->|\bto\b)\s*{_PLACE}", re.I)
_TRIP = re.compile(r"往返|来回|來回|单程|單程|\bround[- ]?trip\b|\bone[- ]way\b", re.I)
_FLIGHT = re.compile(r"[机機][票場场]|航班|[飞飛]往|[乘搭]机|\b(?:flights?|tickets?|fly)\b", re.I)
_CARD = r"(?:(?:请|請)?(?:改用|换成|換成|使用|用)?(?:测试|測試|演示)卡|沙盒|\b(?:use (?:a |the )?)?(?:test card|sandbox)\b)"
_THIS_FLIGHT = r"(?:[这這](?:个|個|一)?(?:班|趟|架)(?:航班|[机機]票)?|[这這](?:个|個)?(?:航班|[机機]票))"
_SWITCH = re.compile(
    rf"(?:(?:那就|那|好的?|可以|[请請]|[帮幫]我)\s*[,，、]?\s*)*{_CARD}"
    rf"(?:试试|試試|试一下|試一下|[付支]款|支付|出票|(?:[购購][买買]|[买買]|[预預]?[订訂]){_THIS_FLIGHT})?(?:吧)?"
    r"|(?:please\s+)?use\s+(?:a\s+|the\s+)?test card\s+(?:for|to (?:buy|book))\s+this flight",
    re.I,
)
_NUM = r"(?:\d{1,2}|[一二两兩三四五六七八九十廿零〇]{1,3})"
_DATE = re.compile(rf"(?<!\d)(?:\d{{4}}-\d{{2}}-\d{{2}}|(?:(?:\d{{4}}年)?{_NUM}月|下个?月|下個月|本月|这个月|這個月)?{_NUM}[日号號]|今天|明天|后天|後天|\btomorrow\b|\btoday\b)(?!\d)", re.I)
_PARTY = re.compile(rf"({_NUM})\s*(?:个|個|位|名)?\s*(?:成人|成年人|大人|人|\badults?\b|\bpassengers?\b)", re.I)
_BAG = re.compile(rf"(?:托[运運])?(?:行李)?\s*({_NUM})\s*(?:公斤|千克|kg)\s*(?:托[运運])?(?:行李)?", re.I)
_DIRECT = re.compile(r"直[飞飛]|不[转轉][机機]|\bnon[- ]?stop\b", re.I)
_FILLER = re.compile(
    rf"{_CARD}|真实|真實|(?:请|請)?[帮幫]我|麻[烦煩]你|我想|我要|我|可以|想|给我|給我|"
    r"[请請]|(?:预订|預訂|查询|查詢|[买買订訂查搜找看])(?:一[张張]|一下)?|[机機]票|航班|"
    r"出[发發]|去程|回程|返程|返回|回来|回來|回[港程]|起[飞飛]|的|呢|吧|呀|啊|带|帶|含|和|"
    r"\b(?:please|book|buy|find|a|flight|flights|ticket|tickets|on|returning|departing|with)\b|"
    r"[\s,，、。.!！?？:：]+", re.I,
)
_INTRO = re.compile(
    rf"(?:[请請]|[帮幫]我|我想|我要|给我|替我|\s)*(?:{_CARD})?(?:[帮幫]我)?"
    rf"(?:查(?:一下)?|找|搜|[买買订訂]|[预預][订訂])(?:[一张張下]*)?(?:[测測][试試]|沙盒)?(?:[机機]票|航班)[吧啊]?"
    rf"|\b(?:please )?(?:find|book|buy|search for) (?:me )?(?:a |some )?(?:test )?(?:flights?|tickets?)", re.I,
)


def asks_to_search(words):
    return bool(_INTRO.fullmatch(unicodedata.normalize("NFKC", words).strip(" .,，。!?！？")))


_RETURN = re.compile(r"回程|返程|返回|回来|回來|回港|\breturning\b", re.I)
_ROUND = re.compile(r"往返|来回|來回|round", re.I)


def _number(text):
    if text.isdigit():
        return int(text)
    digits = dict(zip("零〇一二两兩三四五六七八九", [0, 0, 1, 2, 2, 2, 3, 4, 5, 6, 7, 8, 9]))
    text = text.replace("廿", "二十")
    if "十" in text:
        tens, ones = text.split("十", 1)
        return (digits[tens] if tens else 1) * 10 + (digits[ones] if ones else 0)
    return digits[text]


def stated_checked_weight(words):
    """Recover only one explicit, affirmative checked-bag weight from a transcript."""
    text = unicodedata.normalize("NFKC", words).casefold()
    bags = list(_BAG.finditer(text))
    if len(bags) != 1:
        return None
    bag = bags[0]
    if bag.start(1) and text[bag.start(1) - 1] in ".0123456789":
        return None
    before = re.split(r"[,。!?！？]", text[:bag.start()])[-1]
    after = re.split(r"[,。!?！？]", text[bag.end():])[0]
    phrase = before + bag[0] + after
    if (not re.search(r"托[运運]|\bchecked\b", phrase)
            or re.search(r"不|没|沒|[别別]|[无無]|取消|手提|随身|隨身|登[机機]|"
                         r"\b(no|not|without|remove|cancel|carry[- ]?on|hand luggage)\b", phrase)):
        return None
    try:
        amount = _number(bag[1])
    except (ValueError, KeyError):
        return None
    return amount if 1 <= amount <= 60 else None


def _day(token, base):
    if token in ("今天", "today", "明天", "tomorrow", "后天", "後天"):
        return base + timedelta(days={"今天": 0, "today": 0, "明天": 1, "tomorrow": 1, "后天": 2, "後天": 2}[token])
    if "-" in token:
        return date.fromisoformat(token)
    match = re.fullmatch(rf"(?:(?:(\d{{4}})年)?({_NUM})月|(下个?月|下個月|本月|这个月|這個月))?({_NUM})[日号號]", token)
    year, month, relative, day = match.groups()
    day = _number(day)
    if month:
        month = _number(month)
        y = int(year) if year else base.year + ((month, day) < (base.month, base.day))
        return date(y, month, day)
    # A bare day means its next occurrence. Explicit months must contain that day.
    if not 1 <= day <= 31:
        raise ValueError("Invalid day")
    offset = int(bool(relative and relative.startswith("下")))
    for i in range(offset, offset + (1 if relative else 3)):
        y, m = divmod(base.year * 12 + base.month - 1 + i, 12)
        if day <= calendar.monthrange(y, m + 1)[1]:
            candidate = date(y, m + 1, day)
            if candidate >= base:
                return candidate
    raise ValueError("Invalid day in selected month")


def _airport(name):
    return _ALIASES.get(name) or ([name.upper()] if known_airport(name.upper()) else None)


def recent_search_declined(items, words):
    """A declarative itinerary can also continue a language exercise."""
    stop = re.compile(r"(?:不(?:要|用)|别|別|不要替我|无需|無需)\s*(?:查|[搜买買订訂]|付款|預訂|预订)|"
                      r"\b(?:do not|don['’]t|without)\s+(?:search|book|buy|pay)", re.I)
    request = re.compile(r"(?:[帮幫]我|[请請]|我要|我想|重新|现在|現在)?(?:[买買订訂搜查找]|[预預][订訂]).{0,15}(?:[机機]票|航班)|"
                         r"\b(?:find|book|buy|search)\b.{0,24}\b(?:flight|ticket)", re.I)
    if request.search(words) and not stop.search(words):
        return False
    for item in reversed(items):
        if item.get("role") != "user":
            continue
        prior = item.get("text", "")
        if stop.search(prior):
            return True
        if request.search(prior):
            return False
    return False


def command_words(words):
    text = unicodedata.normalize("NFKC", words).strip(" .,，。!?！？")
    return re.sub(r"^(?:[呃嗯额啊][\s,，、。]*)+", "", text)


def test_card_switch(words):
    text = command_words(words)
    return bool(_SWITCH.fullmatch(text)) or test_mode_continuation(text)


def names_this_flight(words):
    return bool(re.search(rf"{_THIS_FLIGHT}|\bthis flight\b", words, re.I))


def expects_fare_lookup(words):
    """Recognise a real itinerary before speaking, even when fillers need the model."""
    text = unicodedata.normalize("NFKC", words).casefold()
    if re.search(r"别查|別查|不(?:要|用)查|只.{0,5}复述|只.{0,5}複述|练习|練習|"
                 r"\b(?:don't|do not) (?:check|search|book|buy)\b", text):
        return False
    if re.search(r"天气|天氣|行程.{0,5}(?:记|記)下来|記下來|\bforecast\b", text):
        return False
    route = _ROUTE.search(text)
    return bool(route and _DATE.search(text) and (
        _FLIGHT.search(text) or _TRIP.search(text) or re.search(r"[飞飛]", route[0])
    ))


def interpret(words, prior, now):
    """Return None for unsupported terms, or (fields, missing, seller words)."""
    text = unicodedata.normalize("NFKC", words).casefold().strip()
    if len(text) > 240 or not text:
        return None
    prior = prior or {}
    trip = list(_TRIP.finditer(text))
    routes = list(_ROUTE.finditer(text))
    dates = list(_DATE.finditer(text))
    if len(routes) > 1 or len(trip) > 1 or len(dates) > 2:
        return None
    if not prior and not (routes and (_FLIGHT.search(text) or trip)):
        return None
    fields = dict(prior.get("fields", {}))
    if routes:
        a, b = (_airport(v) for v in routes[0].groups())
        if not a or not b or set(a) & set(b):
            return None
        fields.update(origin=a, destination=b)
    party = list(_PARTY.finditer(text))
    bags = list(_BAG.finditer(text))
    if len(party) > 1 or len(bags) > 1:
        return None
    if not any((routes, dates, trip, party, bags, _DIRECT.search(text))):
        return None
    # Never silently drop a cabin, a budget, an airline, a negation or another city.
    residue = text
    for pattern in (_ROUTE, _DATE, _TRIP, _PARTY, _BAG, _DIRECT, _FILLER):
        residue = pattern.sub(" ", residue)
    if residue.strip():
        return None
    if trip:
        fields["roundtrip"] = bool(_ROUND.search(trip[0][0]))
        if not fields["roundtrip"]:
            fields.pop("return_date", None)
    seller = words if re.search(_CARD + r"|真实|真實", text, re.I) else prior.get("seller", "")
    try:
        if party:
            fields["adults"] = _number(party[0][1])
        if bags:
            fields["checked_bag_kg"] = _number(bags[0][1])
        if _DIRECT.search(text):
            fields["nonstop"] = True
        today = departure_day(now, (fields.get("origin") or [None])[0])
        roles = []
        for i, item in enumerate(dates):
            before = re.split(r"[,，。]", text[dates[i-1].end() if i else 0:item.start()])[-1]
            after = re.split(r"[,，。]", text[item.end():dates[i+1].start() if i+1 < len(dates) else None])[0]
            label = re.match(r"\s*(回程|返程|返回|回来|回來|回港|出[发發]|去程)", after)
            prefix = re.search(r"(回程|返程|返回|回来|回來|回港|出[发發]|去程|returning|departing)\s*$", before, re.I)
            cue = label or prefix
            roles.append(bool(_RETURN.fullmatch(cue[1])) if cue else None)
        if len(roles) == 2:
            if roles[0] is None:
                roles[0] = not roles[1] if roles[1] is not None else False
            if roles[1] is None:
                roles[1] = not roles[0]
            if roles[0] == roles[1]:
                return None
        for i in sorted(range(len(dates)), key=lambda n: bool(roles[n])):
            item = dates[i]
            returning = roles[i] if roles[i] is not None else prior.get("missing") == "return" and not routes
            base = today
            if returning and fields.get("departure") and item[0] not in ("今天","明天","后天","後天","today","tomorrow"):
                base = date.fromisoformat(fields["departure"])
            value = _day(item[0], base)
            if value < today:
                raise ValueError("Departure in the past")
            fields["return_date" if returning else "departure"] = value.isoformat()
            if returning:
                if fields.get("roundtrip") is False:
                    raise ValueError("Contradictory trip")
                fields["roundtrip"] = True
        if not fields.get("origin"):
            missing = "route"
        elif not fields.get("departure"):
            missing = "departure"
        elif fields.get("roundtrip") and not fields.get("return_date"):
            missing = "return"
        else:
            request = {k: v for k, v in fields.items() if k != "roundtrip"}
            return MarketFlightRequest.model_validate(request).model_dump(mode="json"), None, seller
    except (ValueError, KeyError):
        return None
    return fields, missing, seller
