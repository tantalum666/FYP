"""Short unambiguous commands. Rich, inverted and compound requests go to the shared tool."""

import re
from datetime import timedelta

from ..flight_booking.itinerary_text import _day
from ..hkd import read_count
from ..trip_planning.brief import normalized
from .brief import Brief
from .preferences import Preference

WHEN = r"(?P<day>\d{4}-\d{2}-\d{2}|今天|明天|后天|(?:本|这|下)(?:周|星期)[一二三四五六日天])"
HOUR = r"(?:(?P<period>早上|上午|下午|晚上)?(?P<hour>[一二两三四五六七八九十\d]{1,3})(?:点(?P<half>半)?|:(?P<minute>\d\d)))?"
ITEM = r"(?P<count>[一二两三四五六七八\d]{1,2})"
LENGTH = r"(?:[, ]*(?:每次|每段)(?P<length>[一二两三四五六七八九十\d]{1,3})(?P<unit>小时|分钟))?"


def day_of(token, today):
    if not token:
        return None
    if callable(today):
        today = today()
    if re.match(r"[这本下]", token):
        day = "一二三四五六日".index(token[-1].replace("天", "日"))
        return today + timedelta(days=day - today.weekday() + (7 if token[0] == "下" else 0))
    return _day(token, today)


def clock(match):
    if not match["hour"]:
        return None
    hour = read_count(match["hour"])
    if match["period"] in ("下午", "晚上") and hour < 12:
        hour += 12
    minute = int(match["minute"] or (30 if match["half"] else 0))
    return f"{hour:02d}:{minute:02d}"


def parse(text, prior, today):
    text = normalized(text).replace("，", ",")
    if prior == "trip":
        from ..price_watches import requested_target

        target = requested_target(text)
        if (
            target
            and not target.get("kind")
            and not re.search(r"新行程|另查|换个|改成|第[一二三123]套|另一个|购物|商品|餐厅", text)
        ):
            return Brief(kind="trip", watch=True)
    if re.search("上次|保存|之前", text) and (
        m := re.fullmatch(
            r"(?:帮我|请|回到|重查|继续|查一下|重新查|看看|之前|上次|保存|已|的|\s)*"
            r"(?P<city>[\u4e00-\u9fff]{2,5}?)(?:的)?(?:机酒|行程)"
            r"(?:现在|继续|最近|重新|再|查|一次|一遍|一下|报价|多少钱|价格|还有吗|查价|核价|怎么样了|有变化吗|\s)*",
            text,
        )
    ):
        from ..trip_planning.places import locate

        city = locate(m["city"])[0]
        if city:
            return Brief(kind="resume", title=city.name)
    if re.fullmatch(
        r"(?:帮我|打开|看看|查一下|查看|我想看|显示|接着|继续|回到|说说| )*"
        r"(?:我的安排|我(?:的)?(?:已保存|保存的|正在跟进的)(?:计划|安排|行程)|之前的安排|正在跟进的计划|行程跟进|跟进进度)(?:吧|怎么样了|有变化吗)?"
        r"|(?:show |review )?(?:my )?(?:saved|active) plans"
        r"|(?:show |show me |i want to know about )?my plans",
        text,
    ):
        return Brief(kind="list")
    if re.fullmatch(
        r"(?:看看|查看|打开|管理|调整|显示|说说| )*(?:我的|常用|已保存的)(?:长期)?偏好(?:设置)?|(?:show )?my preferences",
        text,
    ):
        return Brief(kind="preferences")
    if re.fullmatch(
        r"(?:帮我|请|重新|再|去| )*(?:核实|核验|核对|确认一下|查验)(?:一下)?(?:刚才的|我的|原来的|最近的)?(?:订单|订单回执|付款回执|订单和付款|付款结果)|verify (?:my )?(?:last )?order",
        text,
    ):
        return Brief(kind="orders")
    if prior == "trip" and re.fullmatch(
        r"(?:那就|帮我|请|开始|先)*(?:准备(?:一下)?这(?:次|趟)(?:行程|旅行)|行前准备(?:与跟进)?)(?:吧)?"
        r"|(?:please )?prepare (?:this trip|& monitor)", text,
    ):
        return Brief(kind="trip", watch="跟进" in text or "monitor" in text)
    if re.fullmatch(
        r"(?:帮我|请|把|这趟|这套|这个|这次|的|机酒|行程|旅行|方案|一起|一下|继续| )*(?:跟进|盯着|保存|留意|盯价|做出行准备|安排一下|记下来|记下|帮我安排|提醒我准备)(?:这套|这个|这次|这趟|的|机酒|行程|方案|旅行|一下|吧|价格|出发前提醒我|降价告诉我|日历变化|有变化告诉我|[, ])*(?:吧)?|(?:track|save|watch) (?:this|the) (?:trip|itinerary)",
        text,
    ) and (prior == "trip" or re.search(r"机酒|行程|这趟|旅行|trip|itinerary", text)):
        return Brief(kind="trip", watch=bool(re.search("跟进|盯|留意|变化|降价|track|watch", text)))
    if prior == "product" and re.fullmatch(
        r"(?:帮我|再|回到|返回|回去看|看看|打开|刚才|那份|原来|的| )*(?:购物清单|采购清单)|back to (?:my |the )?shopping list",
        text,
    ):
        return Brief(kind="return_to_list")
    if prior == "shopping_lines":
        if m := re.fullmatch(
            r"(?:请|帮我|我想|我要|那就|就|看看|先|核实|核对|核价|选|检查|买|查看|清单|里面|的| )*"
            r"第\s*([一二三四1-4])\s*(?:个|种|项|件|样|款)(?:的价格|商品|吧)?",
            text,
        ):
            return Brief(kind="item", number=read_count(m[1]))
        prior = "personal"
    if prior == "personal":
        if m := re.fullmatch(
            r"(?:那就|不如|还是|那|改成|换成|只|再|排|安排|改为|压缩到|缩短到|每次|每段|只要|[, ])*"
            r"(?:(?P<count>[一二两三四五六七八1-8])(?:次|段)(?:准备|练习)?[, ]*(?:每次|每段)?)?"
            r"(?:(?P<half>半(?:个)?小时)|(?P<length>[一二两三四五六七八九十\d]{1,3})(?P<unit>小时|分钟))"
            r"(?:吧|好了|就好|[ ,]*(?:其他|其余)(?:照旧|不变))?", text
        ):
            length = 30 if m["half"] else read_count(m["length"]) * (60 if m["unit"] == "小时" else 1)
            return Brief(kind="revise", minutes=length, sessions=read_count(m["count"]) if m["count"] else None)
        if m := re.fullmatch(r"(?:把)?(?:截止日期|截止时间|截止日|期限)(?:改|延|推迟|换)(?:到|成|为)" + WHEN + HOUR + r"(?:吧)?", text):
            return Brief(kind="revise", day=day_of(m["day"], today), at=clock(m))
        if re.fullmatch(
            r"(?:请|帮我|再|给|这份|清单|商品|一起|的| )*(?:重新比价|重查价格|重新选商品|compare again)",
            text,
        ):
            return Brief(kind="revise")
        if re.fullmatch(r"重新查价|刷新报价|reprice|refresh prices", text):
            return Brief(kind="resume")
        if re.fullmatch(
            r"(?:帮我|找找|看看|看一下|还有|给我|换|找|选|个|别的|其他|有没有|这趟|的|还有什么| )*(?:机酒备选|备选方案|替代方案|其他方案)(?:吧|吗)?|(?:show |find )?(?:me )?(?:other |alternative )?trips?",
            text,
        ):
            return Brief(kind="resume", alternatives=True)
        if m := re.fullmatch(
            r"(?:重新|继续|打开|查查|看看|接着|恢复|再查|更新|核价)+第([一二三四五六七八九十\d]+)(?:个|项|条|份|趟)(?:安排|计划|行程)?(?:吧)?",
            text,
        ):
            return Brief(kind="resume", number=read_count(m[1]))
        if m := re.fullmatch(
            r"(?:时间(?:的话)?[ ,]*)?(?:都|全部|帮我)?(?:改到|改成|换成|换到|都放在|只排|安排在|放到)?"
            r"(上午|早上|下午|晚上)(?:吧|做|准备|的时间)?(?:[ ,]*(?:其他|其余|别的)(?:照旧|不变))?",
            text,
        ):
            return Brief(
                kind="revise",
                period={
                    "早上": "morning",
                    "上午": "morning",
                    "下午": "afternoon",
                    "晚上": "evening",
                }[m[1]],
            )
        if m := re.fullmatch(
            r"(?:改成|改为|换成|那就)?" + ITEM + r"(?:次|段)" + LENGTH + r"(?:吧)?", text
        ):
            return sessions(m, "revise")
    if m := re.fullmatch(
        r"(?:请|帮我|我|想|要|约|安排|个|一场|一下|和朋友|跟朋友|朋友| )*"
        + WHEN
        + r"[, ]*"
        + HOUR
        + r"(?:和朋友|和同学|跟朋友|朋友|同学|想|要|有个|的|来个|一起| )*(?:聚餐|聚会|吃晚饭|吃饭)"
        r"(?:帮我安排(?:一下)?|吧|[, ])*(?:提前一天提醒我(?:订位|订座)?)?",
        text,
    ):
        return Brief(kind="meal", day=day_of(m["day"], today), at=clock(m), prep_minutes=1440)
    if m := re.fullmatch(
        r"(?:我|帮我| )*"
        + WHEN
        + r"[, ]*"
        + HOUR
        + r"(?:前|要|有|做|的|交|个| )*(?P<title>项目(?:演示|汇报|展示|答辩)?|论文答辩|汇报|演讲|答辩|考试|课堂展示|报告)"
        r"(?:前|之前|帮我|准备|安排|排|安排好|分|留|想|提前|需要|[, ])*"
        + ITEM
        + r"(?:次|段)(?:准备时间|准备|练习|排练|时间|复习)?"
        + LENGTH
        + r"(?:吧)?",
        text,
    ):
        return sessions(m, "project", title=m["title"], day=day_of(m["day"], today), at=clock(m))
    if m := re.fullmatch(
        r"(?:以后|请记住|帮我记住|记住)(?:我|以后|买|的|平时|一般|通常|穿|要|选|默认| )*"
        r"t[- ]?(?:shirt|恤)(?:都|选|穿|要|买|喜欢|默认|用|是|[, ])*"
        r"(纯白|白色|黑色|蓝色)?(?:的|[, ])*(xxl|xl|xs|s|m|l)(?:码|吧)?",
        text,
    ):
        color = {"纯白": "White", "白色": "White", "黑色": "Black", "蓝色": "Blue"}.get(m[1])
        return Brief(
            kind="preferences",
            preference=Preference(category="tshirt", color=color, size=m[2].upper()),
        )
    if m := re.fullmatch(
        r"(?:帮我|请)?(?:清除|忘掉|删除|忘记)(?:我的|我)?(t恤|t-shirt|出行|旅行|项目|聚餐)(?:的)?(?:常用)?偏好",
        text,
    ):
        category = {
            "t恤": "tshirt",
            "t-shirt": "tshirt",
            "出行": "travel",
            "旅行": "travel",
            "项目": "project",
            "聚餐": "meal",
        }[m[1]]
        return Brief(kind="forget_preference", preference=Preference(category=category))
    return None


def ground_dates(brief, words, today):
    """A weekday the owner actually said outranks a model's date arithmetic.

    A bare week has no implied day. Treat it as a search interval; the returned
    slot is explicitly tentative and calendar writes still require a tap.
    """
    if brief.kind not in {"meal", "project"}:
        return brief
    text = normalized(words)
    if brief.kind == "project":
        return project_deadline(brief, text, today)
    weekdays = list(re.finditer(r"(?:本|这|下)(?:个)?(?:周|星期)[一二三四五六日天]", text))
    if len(weekdays) == 1 and not re.search(
        r"不要|除了|排除|之前|之后|以[前后]|到下|或者|还是|改到|除外|避开|周末|(?:周|星期)[一二三四五六日天]到",
        text,
    ):
        day = day_of(weekdays[0][0].replace("个", ""), today)
        return brief.model_copy(update={"day": day, "earliest": day})
    if (
        not weekdays
        and re.search(r"下(?:个)?(?:周|星期)", text)
        and not re.search(
            r"\d[号日月-]|(?:周|星期)[一二三四五六日天]|[本这]周|那天|工作日|月底|周[初中尾]|第[一二三四五六七]",
            text,
        )
    ):
        monday = today + timedelta(days=7 - today.weekday())
        if re.search(r"周末|星期末", text):
            monday += timedelta(days=5)
        return brief.model_copy(update={"earliest": monday, "day": None})
    return brief


def project_deadline(brief, text, today):
    """Anchor the actual presentation day separately from preferred preparation days."""
    goal = r"(?:演示|汇报|答辩|考试|展示|上台|截止|交报告|交作业|交论文|交付)"
    anchor = re.search(
        r"(?P<when>(?:下个?|本|这)?(?:周|星期)[一二三四五六日天])"
        r"(?P<where>[^,。;.!?]{0,14}?)" + goal,
        text,
    )
    if not anchor or re.search("改到|改成|或者|不是|除了|避开|不要|别排|取消", text):
        return brief
    when = anchor["when"].replace("个", "")
    if when.startswith(("周", "星期")):
        day = day_of("本" + when, today)
        if day < today or re.search("下个?(?:周|星期)", text):
            day += timedelta(days=7)
    else:
        day = day_of(when, today)
    if day < today:
        return brief
    if brief.earliest and brief.earliest > day:
        return brief
    return brief.model_copy(update={"day": day})


def sessions(m, kind, **kwargs):
    minutes = read_count(m["length"]) * (60 if m["unit"] == "小时" else 1) if m["length"] else None
    return Brief(kind=kind, minutes=minutes, sessions=read_count(m["count"]), **kwargs)


def direct(words, prior, today):
    if len(words) > 128:
        return None
    try:
        return parse(words, prior, today)
    except (ValueError, TypeError, KeyError, OverflowError):
        return None
