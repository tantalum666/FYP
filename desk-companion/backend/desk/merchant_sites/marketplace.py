"""A marketplace item is bound to its site, region and product ID, never to a redirect."""

from dataclasses import dataclass
import json
import re
from urllib.parse import parse_qsl, quote

from .public import destination
from .request import SITES

MARKETPLACES = frozenset({"amazon", "ebay", "shopee"})
TEST_STORE = "market_test"
WHOLE_CURRENCIES = frozenset({"JPY", "VND"})
# A default market is a catalogue region, never a delivery promise.
REGIONS = {
    "amazon": {
        "US": ("www.amazon.com", "USD"),
        "GB": ("www.amazon.co.uk", "GBP"),
        "SG": ("www.amazon.sg", "SGD"),
        "JP": ("www.amazon.co.jp", "JPY"),
        "CA": ("www.amazon.ca", "CAD"),
        "DE": ("www.amazon.de", "EUR"),
        "AU": ("www.amazon.com.au", "AUD"),
    },
    "ebay": {
        "US": ("www.ebay.com", "USD"),
        "GB": ("www.ebay.co.uk", "GBP"),
        "HK": ("www.ebay.com.hk", "HKD"),
        "CA": ("www.ebay.ca", "CAD"),
        "DE": ("www.ebay.de", "EUR"),
        "AU": ("www.ebay.com.au", "AUD"),
    },
    "shopee": {
        "SG": ("shopee.sg", "SGD"),
        "TW": ("shopee.tw", "TWD"),
        "MY": ("shopee.com.my", "MYR"),
        "TH": ("shopee.co.th", "THB"),
        "PH": ("shopee.ph", "PHP"),
        "VN": ("shopee.vn", "VND"),
        "ID": ("shopee.co.id", "IDR"),
    },
}
ROOTS = {
    host.removeprefix("www."): (site, market)
    for site, regions in REGIONS.items()
    for market, (host, _) in regions.items()
}
TOKENS = {
    "amazon": r"[A-Z0-9]{10}",
    "ebay": r"[1-9][0-9]{7,14}",
    "shopee": r"[1-9][0-9]{0,15}\.[1-9][0-9]{0,15}",
}
LINK = re.compile(r"https?://[^\s<>，。！？、\u3400-\u9fff]+", re.I)
COUNTRIES = {
    "US": r"美[国國]|美站|USA?|United States",
    "GB": r"英[国國]|英站|UK|GB|Britain",
    "JP": r"日本|日[亚亞站]|JP|Japan",
    "SG": r"新加坡|新[国國]站|SG|Singapore",
    "TW": r"[台臺][湾灣]|TW|Taiwan",
    "MY": r"[马馬][来來]西[亚亞]|MY|Malaysia",
    "HK": r"香港|HK|Hong Kong",
    "AU": r"澳洲|澳大利[亚亞]|AU|Australia",
    "DE": r"德[国國]|DE|Germany",
    "CA": r"加拿大|Canada|CA",
    "TH": r"泰[国國]|Thailand|TH",
    "VN": r"越南|Vietnam|VN",
    "ID": r"印尼|Indonesia|ID",
    "PH": r"菲律[宾賓]|Philippines|PH",
}
_BRAND = r"(?:amazon|e[ -]?bay|shopee|[亚亞][马馬][逊遜]|[虾蝦]皮)"


def market_for(site, words, *, fallback=None):
    """Only nearby explicit storefront names select a market. A destination is not a store."""
    text = LINK.sub("", words).strip()
    found = set()
    for root, (brand, market) in ROOTS.items():
        if brand == site and re.search(
            r"(?<![a-z0-9-])" + re.escape(root) + r"(?![a-z0-9.-])", text, re.I
        ):
            found.add(market)
    for code, names in COUNTRIES.items():
        name = rf"(?:(?<![a-z])(?:{names})(?![a-z]))"
        if re.search(
            rf"{_BRAND}\s*{name}(?:站|版|区|區)?|{name}\s*(?:站的?|的)?\s*{_BRAND}|{name}[站版](?:点|點)?",
            text,
            re.I,
        ):
            found.add(code)
    if not found:
        return fallback or next(iter(REGIONS[site]))
    return next(iter(found)) if len(found) == 1 and found <= REGIONS[site].keys() else None


@dataclass(frozen=True)
class Listing:
    site: str
    market: str
    code: str

    def __post_init__(self):
        if self.market not in REGIONS.get(self.site, {}) or not re.fullmatch(
            TOKENS[self.site], self.code
        ):
            raise ValueError("Unrecognized marketplace item")

    @property
    def url(self):
        host = REGIONS[self.site][self.market][0]
        path = {"amazon": "dp/", "ebay": "itm/", "shopee": "product/"}[self.site]
        return f"https://{host}/{path}{self.code.replace('.', '/')}"

    @property
    def currency(self):
        return REGIONS[self.site][self.market][1]

    @property
    def identity(self):
        return f"{self.site}/{self.market}/{self.code}"

    def facts(self):
        return {"market": self.market, "item_code": self.code, "site": self.site}

    def reference(self):
        label = SITES[self.site][0]
        return {
            **self.facts(),
            "title": f"{label} · {self.code}",
            "platform": label,
            "seller": "",
            "url": self.url,
            "currency": self.currency,
            "total_minor": None,
            "basis": "link",
        }

    @classmethod
    def from_offer(cls, item):
        return cls(item["site"], item["market"], item["item_code"])


def _safe_extras(url, from_index):
    if not url.query:
        return True
    if not from_index:
        return False
    # Search engines sometimes attach variant hints or campaign tags.
    # Drop them and never treat them as seller confirmation of a variant.
    try:
        params = parse_qsl(url.query, strict_parsing=True, max_num_fields=8, keep_blank_values=True)
        if len(dict(params)) != len(params):
            return False
        for key, value in params:
            if key == "extraParams" and len(value) < 240:
                obj = json.loads(value)
                if (
                    not isinstance(obj, dict)
                    or set(obj) - {"display_model_id", "model_selection_logic"}
                    or any(type(v) is not int for v in obj.values())
                ):
                    return False
            elif not (
                key in {"ref", "tag", "utm_source", "itmmeta", "hash", "itmprp", "th", "psc"}
                and re.fullmatch(r"[a-zA-Z0-9_~.:-]{1,150}", value)
            ):
                return False
        return True
    except (TypeError, ValueError, RecursionError):
        return False


def listing(url, *, from_index=False):
    u = destination(url)
    if not u or not _safe_extras(u, from_index):
        return None
    pair = ROOTS.get(u.hostname.removeprefix("www."))
    if not pair:
        return None
    site, market = pair
    if not u.path.isascii() or re.search(
        r"(?i)%(?:2f|2e|25|3f|23|40|00|5c)|%(?![0-9a-f]{2})", u.path
    ):
        return None
    slug = r"[^/?#]{1,560}"
    code = TOKENS[site]
    if site == "shopee":
        match = re.fullmatch(rf"/(?:{slug})?-i\.({code})/?", u.path)
        if not match:
            match = re.fullmatch(r"/product/([1-9][0-9]{0,15})/([1-9][0-9]{0,15})/?", u.path)
            if match:
                return Listing(site, market, match[1] + "." + match[2])
    elif site == "amazon":
        match = re.fullmatch(rf"/(?:{slug}/)?(?:dp|gp/product)/({code})/?", u.path)
    else:
        match = re.fullmatch(rf"/itm/(?:{slug}/)?({code})/?", u.path)
    return Listing(site, market, match[1]) if match else None


# A price index is a citation for an ASIN reference, not Amazon inventory.
ASIN_INDEX = {
    "pickoryx.com": r"/deals/[\w-]+-([A-Z0-9]{10})/?",
    "eyeontheprice.com": r"/p/([A-Z0-9]{10})/?",
    "specpicks.com": r"/product/([A-Z0-9]{10})/?",
    "nullfake.com": r"/amazon/us/([A-Z0-9]{10})(?:/[\w-]+)?/?",
    "camelcamelcamel.com": r"/(?:[\w-]+/)?product/([A-Z0-9]{10})/?",
}


def indexed_item(url, site, market):
    direct = listing(url, from_index=True)
    if direct:
        return direct if (direct.site, direct.market) == (site, market) else None
    u = destination(url)
    if (
        not u
        or (site, market) != ("amazon", "US")
        or u.query
        or not u.path.isascii()
        or len(u.path) > 480
    ):
        return None
    pattern = ASIN_INDEX.get(u.hostname.removeprefix("www."))
    if pattern and (match := re.fullmatch(pattern, u.path)):
        return Listing("amazon", "US", match[1])
    return None


def search_url(site, market, q):
    host = REGIONS[site][market][0]
    path = {"amazon": "/s?k=", "ebay": "/sch/i.html?_nkw=", "shopee": "/search?keyword="}[site]
    words = " ".join(x for x in (q.product, q.size, q.color) if x)
    return "https://" + host + path + quote(words, safe="")


@dataclass(frozen=True)
class EbaySandboxLink:
    """A handoff to a test listing. Its number has no meaning on eBay's production store."""

    url: str
    code: str
    site = "ebay"
    market = "US"

    def reference(self):
        return {
            "platform": "eBay Sandbox",
            "title": f"eBay Sandbox · {self.code}",
            "item_code": self.code,
            "seller": "",
            "url": self.url,
            "currency": "USD",
            "total_minor": None,
            "basis": "sandbox",
        }


def supplied(words):
    """Admit a single item URL, or a named ASIN / item number in the owner's message."""
    links = LINK.findall(words)
    if links:
        if len(links) != 1:
            return None
        url = links[0].rstrip(".,!?)")
        native = re.fullmatch(
            r"https://(?:www\.)?sandbox\.ebay\.com/itm/(?:[A-Za-z0-9_-]{1,220}/)?([1-9][0-9]{7,14})/?",
            url,
        )
        if native:
            return EbaySandboxLink(url, native[1])
        return listing(url)
    for site, labels in (
        ("amazon", "ASIN"),
        ("ebay", r"eBay\s*(?:item|商品号|物品号|编号)"),
        ("shopee", r"(?:Shopee|[虾蝦]皮)\s*(?:item|商品号|商品編號|编号)"),
    ):
        match = re.search(
            rf"(?<![a-z])(?:{labels})\s*[#:：]?\s*({TOKENS[site]})(?![0-9a-z])", words, re.I
        )
        if match and (market := market_for(site, words)):
            return Listing(site, market, match[1].upper())
    return None


def merchant_address(words):
    """A pasted signed or tracking URL is not sent for model extraction."""
    return any(
        re.search(r"(?i)(?:^https?://|[.@])(?:amazon|ebay|shopee)\.", url)
        for url in LINK.findall(words)
    )
