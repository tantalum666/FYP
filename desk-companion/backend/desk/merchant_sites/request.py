"""The person chooses the seller. The model extracts public search conditions only."""

from datetime import date
from typing import Literal
import re
import unicodedata

from pydantic import Field, field_validator, model_validator
from ..schemas import StrictModel
from ..shopify_catalog_provider import CatalogQuery


class SiteQuery(StrictModel):
    product: str | None = Field(
        None,
        max_length=100,
        description="Plain product keywords. Use English for international catalogues; keep Chinese for Chinese stores.",
    )
    color: str | None = Field(None, max_length=32)
    size: str | None = Field(
        None, max_length=32, description="Size or capacity, e.g. XL or 128 GB."
    )
    quantity: int = Field(
        1,
        ge=1,
        le=20,
        strict=True,
        description="Number of individual selling units requested. Keep the buyer's explicit count.",
    )
    city: str | None = Field(
        None, max_length=70, description="Destination city in English, not a hotel name."
    )
    hotel: str | None = Field(
        None, max_length=100, description="Only a property the user named, preferably in English."
    )
    checkin: date | None = None
    checkout: date | None = None
    adults: int = Field(1, ge=1, le=8, strict=True)
    rooms: int = Field(1, ge=1, le=4, strict=True)
    children: int = Field(0, ge=0, le=10, strict=True)
    test_only: bool = Field(
        False, strict=True, description="True for a rehearsal. Never treat this as consent to act."
    )

    @field_validator("product", "city", "hotel", "color", "size")
    @classmethod
    def safe_words(cls, value):
        if value is None:
            return None
        value = " ".join(unicodedata.normalize("NFKC", value).split())
        # No addresses, links, contact details, account material or instructions.
        CatalogQuery.product_only(value)
        if (
            not value
            or re.search(
                r"[@:/?#&=\\<>{}\[\]|%]|(?:\d[\s.-]*){7,}|\b(?:password|passport|secret|token|phone|email|address|username)\b|密码|密碼|地址|邮箱|電郵|信用卡|身份证|身份證",
                value,
                re.I,
            )
            or any(unicodedata.category(c).startswith("C") for c in value)
        ):
            raise ValueError("Use only short public product or accommodation search words")
        return value

    @model_validator(mode="after")
    def one_search(self):
        if (self.product or self.size or self.color or self.quantity != 1) and (
            self.city
            or self.hotel
            or self.checkin
            or self.checkout
            or self.rooms != 1
            or self.adults != 1
            or self.children
        ):
            raise ValueError("Choose a single type of search")
        return self


class DemoItem(StrictModel):
    """The test shop's vocabulary, without any assumed stock or prices."""

    product: Literal["T-shirt", "USB flash drive", "notebook", "water bottle", "other"] | None = (
        Field(
            None,
            description="Short sleeves or 短袖 mean T-shirt. Use other for unlisted products or unsupported styles.",
        )
    )
    color: Literal["pure white", "white", "black", "other"] | None = Field(
        None, description="Map plain or solid white to pure white. Other colors must use other."
    )
    size: Literal["XL", "L", "128 GB", "64 GB", "500 ml", "A5", "other"] | None = None
    quantity: int = Field(1, ge=1, le=20, strict=True)


TOOL = {
    "name": "merchant_search",
    "description": (
        "Search another store or hotel site explicitly requested by the owner, including a change "
        "away from Shopify or Nuitée. The desk binds the site from the user's actual words. "
        "Keep their requirements across turns. Send product and variant or hotel, city and dates, "
        "never both. For an explicit Mews demo use dates and adults only. If the person didn't "
        "name an item or give stay dates, ask for missing details. No checkout or reservation authority."
    ),
    "parameters": SiteQuery.model_json_schema(),
}
DEMO_ITEM_TOOL = {
    "name": "merchant_search",
    "description": "Read the independent WooCommerce test store only. Preserve explicit conditions. "
    "Omit unspecified filters. Do not substitute items, create an order or assume availability.",
    "parameters": DemoItem.model_json_schema(),
}

RETAIL = {
    "taobao": ("淘宝", r"淘[宝寶]|(?<![a-z])taobao(?![a-z])"),
    "tmall": ("天猫", r"天[猫貓]|(?<![a-z])tmall(?![a-z])"),
    "jd": ("京东", r"京[东東]|(?<![a-z])(?:jd\.com|jingdong|jd)(?![a-z])"),
    "amazon": ("Amazon", r"[亚亞][马馬][逊遜]|(?<![a-z])amazon(?![a-z])"),
    "ebay": ("eBay", r"(?<![a-z])ebay(?![a-z])"),
    "lazada": ("Lazada", r"(?<![a-z])lazada(?![a-z])|[来來][赞贊][达達]"),
    "shopee": ("Shopee", r"(?<![a-z])shopee(?![a-z])|[虾蝦]皮"),
    "hktvmall": ("HKTVmall", r"(?<![a-z])hktv\s*mall(?![a-z])|香港[电電][视視]商[场場]"),
    "retail": ("OmniCommerce", r"(?<![a-z])omni\s*commerce(?![a-z])"),
    "woo": ("WooCommerce", r"(?<![a-z])woo\s*commerce(?![a-z])"),
}
STAYS = {
    "trivago": ("trivago", r"(?<![a-z])trivago(?![a-z])"),
    "booking": (
        "Booking.com",
        r"(?<![a-z])booking\s*(?:[.点點]\s*com|[网網]|上|查|[订訂]|找|看)|[缤繽]客",
    ),
    "agoda": ("Agoda", r"(?<![a-z])agoda(?![a-z])|安可[达達]"),
    "trip": ("Trip.com", r"(?<![a-z])trip\s*[.点點]\s*com|[携攜]程"),
    "expedia": ("Expedia", r"(?<![a-z])expedia(?![a-z])|智[游遊][网網]"),
    "hotels": ("Hotels.com", r"(?<![a-z])hotels\s*[.点點]\s*com|好[订訂][网網]"),
    "mews": ("Mews", r"(?<![a-z])mews(?![a-z])"),
}
SITES = {**RETAIL, **STAYS}
DEMO = {"mews", "woo"}
_SHOP = r"[买買购購]|[产產]品|商品|[货貨]品|商店|商城|[网網]店|[卖賣]家|下[单單]|\b(?:shop|stores?|products?|buy|order|retail|purchase|shopping)\b"
_STAY = r"酒店|旅[店馆館]|[宾賓][馆館]|住宿|[订訂]房|入住|退房|房[价價间間]|\b(?:hotels?|rooms?|stay|check[- ]?in|accommodation)\b"
_ACTION = r"查|搜|找|看|比[价價]|[换換]|[试試]|[订訂]|[选選]|[价價][格錢钱]|多少[钱錢]|[帮幫]我|有[没沒]有|能不能|打开|打開|\b(?:check|choose|try|book|find|look|use|price|instead|compare|search|on|from|at)\b"
_OTHER = r"(?:别的|別的|其他|其它|另外|另[一個个家]|其他的|[换換][个個家]?|別家|别家)(?:[一個个家間间的]){0,3}(?:平台|地方|商[家店]|[网網][站店]|[渠管]道|[卖賣]家)|\b(?:elsewhere|other (?:web)?sites?|another (?:shop|store|site|website|seller|booking platform))\b"
_DEFAULTS = {"shopify": r"shopify", "nuitee": r"nuit[eé]e(?:\s*connect)?"}
_NEGATIVE = r"(?:不要|不用|不想|[别別]|不走|不从|不在|不用再|除[了去]?|唔[用好]|排除|避开|不[选選])(?:再|走|用|想|[选選]|使用|在|去|通[过過]|[从從]|上|找|查|\s){0,6}$|(?:except|excluding|other than|outside|avoid|without|instead of|not|skip|don['’]t use|do not use)(?:\s+(?:on|from|using|use|via|the))?\s*$"
_TEST = r"(?:[测測][试試]|沙盒|演[练練示]|[试試][订訂]|模[拟擬]|(?<![a-z])(?:test|testing|sandbox|demo|practice)(?![a-z]))"
_EXCLUDED = r"取消[订訂][单單]|[订訂][单單][状狀][态態]|退款|退[货貨]|快[递遞]|物流|[取查]消[预預][订訂]|[邮郵]件|[发發]票|API\s*key|\b(?:refund|order status|tracking|cancel|email|history|receipt)\b"
_SUBJECT_CHANGE = r"提醒|天气|天氣|日[历曆]|安排|记住|記住|[机機]票|航班|[机機][场場]|飞[机往]|[聊说說]天|[现現]在[几幾][点點]|[待代][办辦]|新闻|新聞|\b(?:remind|weather|calendar|flight|message|stock market|time now|news|task)\b"
_SITE = {
    k: re.compile(v, re.I)
    for k, v in {**{k: v for k, (_, v) in SITES.items()}, **_DEFAULTS}.items()
}
_URL = re.compile(r"https?://", re.I)
_OTHER_WORK = re.compile(
    r"[购購][买買][记記][录錄]|[订訂][单單][记記][录錄]|消[费費][记記][录錄]|"
    r"[谁誰]|[创創][办辦始]|[股市]价|股[票價]|[历歷]史|[亚亞][马馬][逊遜]雨林|"
    r"什[么麼]是|是什[么麼]|什[么麼]意思|想吃什|[讲講]个|[给給]我[讲講]|"
    r"写[一篇封首]|翻[译譯]|播[放首音]|[听聽](?:歌|音[乐樂])|[闹鬧][钟鐘]|"
    r"\b(?:who (?:are|is|founded|started)|how did|what is|explain|tell me about|"
    r"translate|play music|stock price|alarm|show my orders)\b",
    re.I,
)
_LIST_JOIN = re.compile(r"\s*(?:和|[与與]|或[者]?|[跟及、]|and|or)\s*", re.I)
_SWITCH = re.compile(r"改|[换換]|[还還]是|instead|switch", re.I)
_NO_SITE = re.compile(r"\s*(?:以外|之外|除外|不要|不[选選])")


def _mentions(text):
    """Keep exclusions on both sides of a list, e.g. 'except A and B' or 'A 和 B 之外'."""
    matches = sorted((m.start(), k, m.end()) for k, p in _SITE.items() for m in p.finditer(text))
    choices, rejected = [], set()
    i = 0
    while i < len(matches):
        start = matches[i][0]
        j = i + 1
        while j < len(matches) and _LIST_JOIN.fullmatch(text[matches[j - 1][2] : matches[j][0]]):
            j += 1
        denied = re.search(_NEGATIVE, text[max(0, start - 48) : start], re.I) or _NO_SITE.match(
            text[matches[j - 1][2] :]
        )
        for _, key, _ in matches[i:j]:
            if denied:
                rejected.add(key)
            elif key not in choices:
                choices.append(key)
        i = j
    return choices, rejected


def test_mode(words):
    clean = re.sub(
        r"(?:不要|不用|[别別]|不做|结束|結束|不[想用]|唔好|非)\s*(?:走|用|[选選]|做)?\s*"
        + _TEST
        + r"|\b(?:not (?:a )?|no |don't use |skip |avoid )"
        + _TEST,
        "",
        words,
        flags=re.I,
    )
    return bool(re.search(_TEST, clean, re.I))


def explicit_site(words):
    """An empty string ends the prior route. None may be a short follow-up."""
    text = unicodedata.normalize("NFKC", words).strip()
    if _URL.search(text) or re.search(_EXCLUDED, text, re.I) or _OTHER_WORK.search(text):
        return ""
    choices, rejected = _mentions(text)
    stay = bool(re.search(_STAY, text, re.I))
    shop = bool(re.search(_SHOP, text, re.I))
    if re.search(_SUBJECT_CHANGE, text, re.I) and not (
        choices
        and (stay or shop)
        and not re.search(
            r"[机機]票|航班|提醒|[记記]住|日[历曆]|待[办辦]|\b(?:flight|remind|calendar|task)\b",
            text,
            re.I,
        )
    ):
        return ""
    if choices:
        k = choices[-1]
        if (len(choices) > 1 or k in rejected) and not _SWITCH.search(text):
            return "choose"
        if k in _DEFAULTS:
            return ""
        if k == "trip" and not stay and re.search(r"[车車][票站]|tickets?", text, re.I):
            return ""
        if stay or shop or re.search(_ACTION, text, re.I) or len(text) <= 22:
            return k
        return ""
    if rejected & SITES.keys() and re.search(rf"{_OTHER}|(?:之|以)外|除外", text, re.I):
        # A mixed catalogue may include an explicitly excluded seller.
        return "choose"
    if "shopify" in rejected and not stay:
        return "retail"
    if "nuitee" in rejected and not shop:
        return "trivago"
    if re.search(_OTHER, text, re.I):
        return "trivago" if stay else "retail" if shop else "choose"
    return "" if rejected else None


def route(words, previous=()):
    current = explicit_site(words)
    if current is not None:
        return current
    # Excluding an attribute ("别的颜色就不用了") or asking for free
    # cancellation should not end the previously chosen merchant.
    if (
        len(words) > 180
        or re.search(
            r"换个话题|換個話題|[机機]票|航班|\b(?:never mind|forget it)\b",
            words,
            re.I,
        )
        or re.fullmatch(
            r"(?:先|那|就|[这這]次)?(?:算了|不要了|不用了|取消|谢谢|謝謝|thank you|stop|no thanks)[。 .!！]*",
            words.strip(),
            re.I,
        )
    ):
        return ""
    for item in previous:
        if item.get("role") != "user" or item.get("tool_context"):
            continue
        old = item.get("text", item.get("body", ""))
        source = explicit_site(old)
        if not source and source is not None:
            break
        if source:
            if (source in RETAIL and re.search(_STAY, words, re.I)) or (
                source in STAYS
                and re.search(_SHOP, words, re.I)
                and not re.search(_STAY, words, re.I)
            ):
                break
            return source
        if not item.get("shown_offer") and not re.search(
            rf"{_STAY}|{_SHOP}|[日号號房晚位人件只个個间間档套]|[0-9]|[色码碼]|[Aa]dults?|night|size|XL|[到至]",
            old,
            re.I,
        ):
            break
    return ""
