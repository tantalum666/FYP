"""Recognize complete, literal item specifications for the direct catalogue path.

This parser does not handle a free-form shopping goal. Unknown descriptions,
constraints, changes and negations are not discarded to fit a simple query.
"""

import re
import unicodedata

from .hkd import read_count
from .shopify_catalog_provider import CatalogQuery, option_value

_COLORS = {
    "白": "White", "黑": "Black", "红": "Red", "紅": "Red", "蓝": "Blue", "藍": "Blue",
    "灰": "Grey", "绿": "Green", "綠": "Green", "粉": "Pink", "黄": "Yellow", "黃": "Yellow",
}
_NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_TOKEN = re.compile(
    r"(?P<product>(?:短袖)?t[ -]?(?:shirts?|[恤裇])|tees?)"
    r"|(?P<size>(?:尺[码碼]|尺寸|size)?\s*(?:[2-5]xl|x{0,3}[sl]|m|x[- ]large|extra large)(?:\s*[码碼])?)"
    r"|(?P<color>(?:[纯純]白|[白黑红紅蓝藍灰绿綠粉黄黃])色?|(?:pure )?white|black|red|blue|grey|green|pink|yellow)"
    r"|(?P<count>(?:[1-9][0-9]?|[一二两兩三四五六七八九十]{1,3})\s*件|one|two|three|four|five)",
    re.I,
)
_SIMPLE = re.compile(r"^(?:(?:我想|我要|帮我|幫我|请|請)?(?:买|買|找|看看|查查)|(?:find|show me|buy) )(.+)$", re.I)
_PRACTICE = re.compile(
    r"(?:现在|現在)?(?:我想|想|我要|帮我|幫我|我们|我們)?(?:先)?"
    r"(?:(?:[测測][试試]|演练|演練|模[拟擬])(?:一下|看看)?(?:[买買][东東]西|[购購]物|[买買]点[东東]西)"
    r"|(?:[购購]物|[买買][东東]西)(?:[测測][试試]|演练|演練))(?:[吧啊])?"
    r"|(?:i want to |let's )?(?:test|try) (?:shopping|a test purchase|buying something)",
    re.I,
)


def practice(message):
    return bool(_PRACTICE.fullmatch(unicodedata.normalize("NFKC", message).strip().rstrip(".!?。")))


def _options(keywords, *, product):
    """Take each dimension once, in either order. All price/checkout paths recheck the SKU."""
    words = unicodedata.normalize("NFKC", keywords).strip().casefold().rstrip(".!?。")
    if len(words) > 150:
        return None
    fields = {}
    while words:
        token = _TOKEN.match(words)
        if not token or token.lastgroup in fields:
            return None
        fields[token.lastgroup] = token[0]
        words = words[token.end():].lstrip(" ,、的")
    if ("product" in fields) != product:
        return None
    options = {}
    if size := fields.get("size"):
        size = re.sub(r"尺[码碼]|尺寸|size|[码碼]", "", size).strip()
        options["size"] = option_value("size", size).upper()
    if color := fields.get("color"):
        color = color.removesuffix("色")
        options["color"] = _COLORS.get(color, option_value("color", color).title())
    if count := fields.get("count"):
        number = _NUMBERS.get(count) or read_count(count.removesuffix("件").strip())
        if not number or number > 99:
            return None
        options["quantity"] = number
    return options


def apparel(keywords):
    options = _options(keywords, product=True)
    return CatalogQuery(query="t-shirt", **options) if options is not None else None


def offline_lookup(message, *, answering=False, previous=None):
    """An explicit, complete product phrase can still start a read without a model."""
    words = message.strip()
    if match := _SIMPLE.fullmatch(words):
        return apparel(match[1])
    if answering:
        return apparel(words)
    if not previous or previous.get("query") != "t-shirt":
        return None
    change = re.sub(
        r"^(?:(?:尺[码碼]|尺寸|[颜顏]色)?(?:改成|[换換]成|改[为為]|[换換]|要)|make (?:that|it) )\s*",
        "", words, flags=re.I,
    )
    options = _options(change.removesuffix("吧"), product=False)
    # Counts alone use the existing selection and budget-aware resize path.
    if not options or not ({"color", "size"} & options.keys()):
        return None
    return CatalogQuery.model_validate({**previous, **options})
