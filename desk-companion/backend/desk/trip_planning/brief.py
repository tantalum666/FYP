"""Read-only trip intent. Basic commands work offline. Variations can use the same typed tool."""

import re
from datetime import date, timedelta
from typing import Literal

from pydantic import Field, model_validator

from ..flight_booking import itinerary_text
from ..hkd import read_count
from ..preference_scope import no_defaults
from ..schemas import StrictModel
from ..weather_city_index import simplified
from .places import AIRPORT_NAMES, NAMES, NATIONS

Mode = Literal["balanced", "price", "time", "comfort"]
Environment = Literal["sandbox", "production"]


class TripFocus(StrictModel):
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    number: int = Field(ge=1, le=3, strict=True)


class TripControl(StrictModel):
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    action: Literal["select", "flights", "hotel", "refresh", "retry", "connections", "late", "overnight"]
    number: int | None = Field(None, ge=1, le=3, strict=True)

    @model_validator(mode="after")
    def paired(self):
        if (self.action in {"select", "hotel", "flights"}) != (self.number is not None):
            raise ValueError("Choose a displayed travel option.")
        return self

    def request(self):
        if self.action == "connections":
            return TripRequest(action="revise", nonstop=False)
        if self.action == "late":
            return TripRequest(action="revise", clear_return_limit=True)
        if self.action == "overnight":
            return TripRequest(action="revise", avoid_red_eye=False)
        return TripRequest(action=self.action, number=self.number)


class TripRequest(StrictModel):
    skip_defaults: bool | None = no_defaults()
    action: Literal["plan", "revise", "show", "select", "refresh", "retry", "flights", "hotel"] = "plan"
    destination: str | None = Field(None, min_length=1, max_length=65)
    origin: str | None = Field(None, min_length=1, max_length=65)
    departure: date | None = Field(None, description="Exact first travel day only, if specified.")
    return_date: date | None = Field(None, description="Departure date of the return flight.")
    earliest: date | None = Field(None, description="Flexible date range start, inclusive.")
    latest: date | None = Field(None, description="Last allowed return day, inclusive.")
    nights: int | None = Field(None, strict=True, ge=1, le=21)
    adults: int | None = Field(None, strict=True, ge=1, le=4)
    checked_bag_kg: int | None = Field(None, strict=True, ge=0, le=60)
    nonstop: bool | None = Field(None, strict=True)
    avoid_red_eye: bool | None = Field(
        None,
        strict=True,
        description="Reject flights arriving or departing at night, or overnight flights.",
    )
    fixed_dates: bool | None = Field(
        None,
        strict=True,
        description="Exact dates are mandatory. Do not suggest shifted itineraries.",
    )
    max_weekdays: int | None = Field(
        None,
        ge=0,
        le=22,
        strict=True,
        description="Hard limit on Mon-Fri dates away. 0 only if the caller expressly excludes weekdays. Leave null for a trip around a weekend.",
    )
    return_by: str | None = Field(
        None,
        pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$",
        description="Land at the home airport no later than this HH:MM on the final day. Omit for unrestricted times.",
    )
    clear_return_limit: bool = Field(default=False, strict=True)
    budget_hkd: int | None = Field(
        None,
        strict=True,
        ge=1,
        le=10000000,
        description="Whole group's flight and hotel budget in HKD only.",
    )
    preference: Mode | None = Field(
        None,
        description="Choose balanced for best value, worth it, 划算 or 性价比. Use price only for the cheapest possible trip.",
    )
    hotel_name: str | None = Field(
        None, max_length=110, min_length=1, description="Specific property requested, in English."
    )
    area: str | None = Field(
        None,
        max_length=48,
        min_length=1,
        description="Area explicitly requested, in English, e.g. Shinjuku.",
    )
    nationality: str | None = Field(
        None, pattern=r"^[A-Z]{2}$", description="Only if supplied by the traveller. Never infer."
    )
    environment: Environment | None = None
    pace: Literal["relaxed", "full"] | None = None
    hotel_brand: str | None = Field(None, min_length=1, max_length=32,
        description="A preferred hotel chain, not a single required property.")
    refundable: bool | None = Field(None, strict=True, description="Require a refundable room.")
    number: int | None = Field(None, strict=True, ge=1, le=3)
    clear_budget: bool = Field(default=False, strict=True)
    flexible_dates: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def valid(self):
        if self.action == "plan" and not self.destination:
            raise ValueError("Which city?")
        if self.clear_budget and self.budget_hkd:
            raise ValueError("Choose one budget.")
        if self.clear_return_limit and self.return_by:
            raise ValueError("Choose one arrival limit.")
        if self.number and self.action not in {"select", "flights", "hotel"}:
            raise ValueError("Only select a displayed option.")
        if self.action in {"show", "select", "refresh", "retry", "flights", "hotel"} and (
            self.model_dump(exclude_none=True, exclude_defaults=True, exclude={"action", "number"})
        ):
            raise ValueError("Revise requirements separately from selecting a result.")
        if (
            self.departure
            and (self.earliest or self.latest)
            and (
                (self.earliest and self.departure < self.earliest)
                or (self.latest and (self.return_date or self.departure) > self.latest)
            )
        ):
            raise ValueError("A fixed trip must fit its stated range.")
        return self


TOOL = {
    "name": "plan_trip",
    "description": (
        "Use first when the owner wants a trip or getaway (including an indirect wish, e.g. 想去东京玩), "
        "or wants to coordinate flights and accommodation. One read checks calendar windows, round trips "
        "and hotels, then compares total, time and quality. A destination alone is sufficient. "
        "Do not invent dates, party, nationality, origin or budget. Pass stated facts only. "
        "Use revise for changed constraints, price/time/comfort preferences, or a new date range on this plan. "
        "Prefer dates around a weekend by default. For a long weekend or three nights, preserve the duration. "
        "Only impose zero weekdays on an explicit weekends-only or no-leave restriction. "
        "Use return_by for deadlines on the return date, never interpret that as the takeoff time. "
        "Use show for status, select for a displayed package, flights or hotel only to open that component. "
        "Use retry to recheck the calendar and fill in missing quotes, refresh for all new prices. "
        "Select by action and number alone. Never repeat criteria or the environment when selecting. "
        "Single-flight and hotel-only requests use their own tools. Do not use for sightseeing facts. "
        "No booking, changes to the calendar or payment. Sandbox prices must be identified as examples."
    ),
    "parameters": TripRequest.model_json_schema(),
}

# Deterministic entry only for a whole, unambiguous travel wish. Do not throw
# away qualifiers, conditions, negation, questions or compound requests.
_CITY = (
    "(?:" + "|".join(map(re.escape, sorted((*NAMES, *AIRPORT_NAMES), key=len, reverse=True))) + ")"
)
_COUNTRY = "(?:" + "|".join(map(re.escape, NATIONS)) + ")?"
_PLACE = _COUNTRY + _CITY
_RESUME = re.compile(
    rf"(?:再|重新|帮我|请|看看|查看|返回|回到|继续|接着|接着看|打开)*"
    rf"(?:刚才|我的|原来|上次|之前|刚刚)?(?:的|那份|那个|那趟|那套)?"
    rf"(?P<city>{_PLACE})?(?:的)?(?:旅行计划|旅行方案|行程方案|机酒方案|旅行安排|出游计划|行程)"
    r"(?:呢|吧|怎么样了|有结果了吗)?|(?:show |open |resume )?(?:my |the )?trip plan",
    re.I,
)


def resume_reference(text):
    return _RESUME.fullmatch(text) if len(text) <= 100 else None


_WISH = re.compile(
    rf"(?>那就|我们|好吧|最近|近期|有空|找个时间|打算|准备|计划|想要|好想|很想|帮我|给我|安排|规划|一下|一趟|去趟|测试|演练|[啊嗯唉那我想请])*"
    rf"(?:从(?P<from>{_CITY})(?:出发)?)?(?:去|到|飞去|前往|去趟|去一趟)?"
    rf"(?P<city>{_PLACE})(?>玩玩|走走|旅行|旅游|度假|自由行|散心|逛逛|出游|一趟旅行|一趟行程|几天|一下|一趟|之旅|的行程|行程|帮我安排|帮我规划|安排一下|怎么安排|怎么去比较好|帮我看看|[去玩吧呢啊呀啦])*",
    re.I,
)
_ENGLISH = re.compile(
    rf"(?:i(?:'d| would)? (?:want|like|love) to (?:go to|visit|travel to)|i(?:'m| am) thinking of (?:going to|visiting)|"
    rf"(?:please )?(?:plan|organize|arrange)(?: me)? (?:a |my )?(?:trip|holiday|vacation|getaway) (?:to|in)|"
    rf"(?:a )?(?:trip|vacation) to|let's go to|take me to) (?P<city>{_CITY})(?: from (?P<from>{_CITY}))?"
    r"(?: (?:for a few days|sometime|for fun|please))?",
    re.I,
)
_HARD = re.compile(
    r"(?:不想|别|不要|不用|不去|不打算|不考虑|只查|只要.{0,2}(?:机票|酒店)|不查|不订|(?:只是|只想)聊|取消|不要安排|只想知道|"
    r"\b(?:do not|don't|never|cancel|only (?:the )?(?:flight|hotel)|no (?:flights?|hotels?))\b)",
    re.I,
)
_TOUR = re.compile(
    r"想去|想飞|去.{1,9}(?:玩|度假|散心|逛)|[旅行]游|旅行|行程|规划|之旅|出游|度假|"
    r"\b(?:trip|holiday|vacation|getaway|visit|travel|go to)\b|(?:机票|航班).{0,8}酒店|酒店.{0,8}(?:航班|机票)",
    re.I,
)
_SPAN = re.compile(r"(?:玩|住|待|去)?([一二三四五六七八九十两\d]{1,3})(天|日游|晚|夜)")
_BUDGET = re.compile(
    r"(?:总预算|预算|合计|总共|一共|最多|别超过|不超过|控制在|压到|budget(?: of)?|under)\s*(?:HK\$|HKD)?\s*([0-9]{1,7}|[一二三四五六七八九十百千万两]+)(?:港币|港元|元|块|hkd)?(?:以内|以下)?",
    re.I,
)
_AREA = {
    "新宿": "Shinjuku",
    "涩谷": "Shibuya",
    "银座": "Ginza",
    "上野": "Ueno",
    "浅草": "Asakusa",
    "池袋": "Ikebukuro",
    "梅田": "Umeda",
    "难波": "Namba",
    "明洞": "Myeongdong",
}
_LIVE = re.compile(
    r"真实|实时|正式|不要(?:用)?(?:沙盒|测试|模拟)|\b(?:real|live|actual|production)\b", re.I
)
_TEST = re.compile(r"测试|演练|沙盒|模拟|\b(?:test|sandbox|demo|rehearsal)\b", re.I)


def explicit_mode(words):
    words = simplified(words)
    if re.search(r"不要(?:用)?(?:沙盒|测试|模拟)|\bno (?:sandbox|test)\b", words, re.I):
        return "production"
    if _LIVE.search(words) and not re.search(r"不(?:要|用)?真实(?:下单|买|付款)", words):
        return "production"
    if _TEST.search(words):
        return "sandbox"
    return None


def normalized(words):
    return re.sub(r"[，。！、？!?]+", " ", simplified(words).casefold()).strip(" .,")


def date_parts(text, today, changes):
    """Only use unambiguous ranges. Leave sentences with other date relations to Sol."""
    tokens = list(itinerary_text._DATE.finditer(text))
    if len(tokens) == 2:
        a, b = tokens
        if not re.fullmatch(
            r"(?:出发|去程|去|走)?\s*(?:到|至|—|–|~|和|,)?\s*", text[a.end() : b.start()]
        ):
            return text
        start = itinerary_text._day(a[0], today)
        end = itinerary_text._day(b[0], start)
        changes.update(departure=start, return_date=end)
        return text[: a.start()] + re.sub(r"^(?:回来|返回|回程|回|回港|返程)", "", text[b.end() :])
    if not tokens and re.search(r"下个?月|这个月|本月", text):
        month = today.replace(day=1)

        def next_month(d):
            return (d + timedelta(days=32)).replace(day=1)

        if re.search(r"下个?月", text):
            month = next_month(month)
        changes.update(
            earliest=max(today + timedelta(days=1), month),
            latest=next_month(month) - timedelta(days=1),
        )
        return re.sub(r"下个?月|这个月|本月", "", text)
    return text


def local_request(words, prior=False, today=None):
    text = normalized(words)
    if len(text) > 160 or _HARD.search(
        re.sub(r"不要红眼(?:航班)?|不要转机|不考虑预算|不想请假|不用请假", "", text)
    ):
        return None
    if prior:
        if resume_reference(text):
            return TripRequest(action="show")
        if re.fullmatch(
            r"(?:(?:刚刚|刚才)?(?:没查到的|失败的)|那|请|帮我)?(?:重试|再试(?:一次|一下|试)?|补查缺失报价|再核对日历)(?:吧)?"
            r"|(?:please )?(?:try again|retry(?: missing (?:fares|quotes))?|recheck (?:my |the )?calendar)", text
        ):
            return TripRequest(action="retry")
        if re.fullmatch(
            r"(?>嗯|那|好的|好|就|要|选择|选|用|我选|帮我选|\s)*(?:这套|这个方案|这一套|当前这套)(?:吧|好了|方案)?|(?:choose |pick |go with )?this (?:one|option|plan)",
            text,
        ):
            return TripRequest(action="select")
        if re.fullmatch(
            r"(?:重新|再)(?:查|算|搜|核对)(?:一下|一次)?(?:机酒|行程|价格|方案|这趟旅行)?|刷新(?:报价|行程|机酒)|refresh(?: the)? (?:trip|prices)",
            text,
        ):
            return TripRequest(action="refresh")
        if m := re.fullmatch(
            r"(?>嗯|好的|好|那|就|要|选择|选|用|看看|我想看|我|帮我选|方案|[\s,])*(?:第)?([123一二三两])(?:套|个|种|组|号|项)?(?:方案)?(?:吧|呢|的)?",
            text,
        ):
            return TripRequest(action="select", number=read_count(m[1]))
        if m := re.fullmatch(
            r"(?>再|先|看看|看|查看|帮我|我要|核对|打开|接着|这套|这个|方案|的|一下|\s)*(机票|酒店|航班|房型)(?:吧|呢)?",
            text,
        ):
            return TripRequest(action="hotel" if m[1] in ("酒店", "房型") else "flights")
    values = {}
    if val := explicit_mode(text):
        values["environment"] = val
    lengths = set()

    def change(m):
        n = read_count(m[1])
        if n is not None:
            values["nights"] = n if m[2] in ("晚", "夜") else n - 1
        lengths.add(values.get("nights") if n is not None else None)
        return ""

    if re.search(
        r"(?:儿童|小孩|孩子|宝宝|婴儿|未成年|美元|美金|人民币|日元|签证|天气|攻略|景点|翻译|英语怎么说|取消|一日游|几月|有什么|多少钱|推荐.{0,4}餐厅)",
        text,
    ):
        return None
    try:
        text = date_parts(text, today, values) if today else text
    except (ValueError, OverflowError, TypeError, KeyError):
        return None
    rest = _SPAN.sub(change, text)
    if None in lengths or len(lengths) > 1:
        return None
    if m := re.search(
        r"(?:回程|回来|返程)?(?:最晚)?([01]?\d|2[0-3]):([0-5]\d)(?:之)?前(?:落地|到家|回来|到港|回港|抵达)",
        rest,
    ):
        if "到家" in m[0]:
            return None
        values["return_by"] = f"{int(m[1]):02d}:{m[2]}"
        rest = rest.replace(m[0], "")
    for pattern, field in (
        (r"([一二两三四\d])\s*(?:个|位|名)?(?:成人|大人|人)", "adults"),
        (r"(\d{1,2})\s*(?:kg|公斤|千克)(?:行李|托运)?", "checked_bag_kg"),
    ):
        if m := re.search(pattern, rest):
            values[field] = read_count(m[1])
            if values[field] is None:
                return None
            rest = rest.replace(m[0], "")
    if m := _BUDGET.search(rest):
        from ..hkd import _read_whole

        try:
            values["budget_hkd"] = (
                int(m[1]) if m[1].isdigit() else _read_whole(m[1].replace("两", "二"))
            )
        except (KeyError, ValueError, TypeError):
            return None
        if not values["budget_hkd"]:
            return None
        rest = rest.replace(m[0], "")
    for area, name in _AREA.items():
        if area in rest:
            values["area"] = name
            rest = re.sub(
                r"(?:住在|住|酒店放在|酒店在|换到|改住|换成)?" + area + "(?:附近|那边|的酒店)?",
                "",
                rest,
            )
            break
    for pattern, field, v in (
        (r"慢慢玩|轻松一点|别太赶|不要太赶|放松一点|节奏慢一点|relaxed pace", "pace", "relaxed"),
        (r"行程紧凑|尽量玩满|多玩几个地方|full days", "pace", "full"),
        (r"只看可退款(?:的)?(?:酒店|房型)?|酒店要能退|只住可取消的酒店|refundable only", "refundable", True),
        (r"不可退也行|退订不限|non[- ]?refundable is fine", "refundable", False),
        (
            r"只在周末|只能周末|只要周末|限周末|只看周末|不想请假|不用请假|周末限定|weekends? only|no time off",
            "max_weekdays",
            0,
        ),
        (r"回程时间不限|几点回来都行|到达时间不限|any return time", "clear_return_limit", True),
        (r"预算不限|不限预算|不考虑预算|不设预算|no budget limit", "clear_budget", True),
        (
            r"不要红眼(?:航班)?|不坐红眼(?:航班)?|避开红眼(?:航班)?|no red[- ]eye(?: flights?)?",
            "avoid_red_eye",
            True,
        ),
        (r"接受红眼(?:航班)?|红眼(?:航班)?也可以|red[- ]eye is fine", "avoid_red_eye", False),
        (r"可以转机|允许转机|不一定要直飞|connections? (?:are |is )?ok", "nonstop", False),
        (
            r"(?:还是|改成|换成|只要|只看|只坐|优先|要|选|改|换|坐)?(?:直飞|不要转机|不转机|nonstop|direct flights?)(?:的|优先)?",
            "nonstop",
            True,
        ),
        (
            r"省钱优先|价格优先|便宜(?:一点|些|点)|最便宜(?:的)?|更便宜(?:的)?|省钱(?:的)?|便宜优先|cheapest|cheaper|lower price",
            "preference",
            "price",
        ),
        (
            r"时间优先|少折腾|时间更好|最快(?:的)?|最省时(?:的)?|多玩(?:一会|一点)|时间短(?:的)?|fastest|more time",
            "preference",
            "time",
        ),
        (r"住好一点|酒店好一点|舒服一点|舒适优先|better hotel|comfort", "preference", "comfort"),
        (r"综合考虑|均衡|平衡|性价比优先|balanced", "preference", "balanced"),
        (r"日期随意|日期不限|时间随意|时间灵活|flexible dates", "flexible_dates", True),
    ):
        if re.search(pattern, rest):
            values[field] = v
            rest = re.sub(pattern, "", rest)
    if prior and "environment" in values:
        rest = re.sub(
            r"(?:用|走|按|改用|只要|先|再|做|换成)?(?:沙盒|演练|测试|模拟|真实|实时)(?:查询|报价|查|走)?",
            "",
            rest,
        )
    rest = rest.strip(" .,，")
    if (m := _ENGLISH.fullmatch(rest)) or (
        _TOUR.search(text) and (m := _WISH.fullmatch(rest.replace(" ", "")))
    ):
        values.update(destination=m["city"], origin=m["from"])
    elif (
        prior
        and values
        and re.fullmatch(
            r"(?:给我|我|想|再|要|改成|换成|换|个|那就|好的|只|把|找|看|这次|按|的|吧|呢|呀|啊|方案|一点|有没有|能不能|来|有|还有|吗|更|点|另外|我们|就|去|住宿|托运|行李|please|make it|show me|and|it|one|a|[\s,])*",
            rest,
        )
    ):
        values["action"] = "revise"
    else:
        return None
    try:
        return TripRequest.model_validate(values)
    except ValueError:
        return None
