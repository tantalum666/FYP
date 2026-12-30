"""A catalogue entry is not a seller offer. Only show prices bound to a matching seller URL."""

import re
import unicodedata
from urllib.parse import quote, urlencode

from ..shopify_catalog_provider import capacities, option_value, pack_size
from ..catalog_keywords import apparel
from ..store import DomainError
from .public import clean_text, destination, minor
from .request import SITES
from .marketplace import listing


SEARCH = {
    "amazon": ("https://www.amazon.com/s", "k"),
    "ebay": ("https://www.ebay.com/sch/i.html", "_nkw"),
    "taobao": ("https://s.taobao.com/search", "q"),
    "tmall": ("https://list.tmall.com/search_product.htm", "q"),
    "jd": ("https://search.jd.com/Search", "keyword"),
    "shopee": ("https://shopee.sg/search", "keyword"),
    "lazada": ("https://www.lazada.sg/catalog/", "q"),
}
MARKETS = {
    "lazada": (r"www\.lazada\.(?:sg|com\.my|co\.th|com\.ph|vn|co\.id)", r"/products/[^/]+\.html"),
    "shopee": (
        r"shopee\.(?:sg|com\.my|co\.th|ph|vn|co\.id)",
        r"/(?:product/\d+/\d+|[^/]+-i\.\d+\.\d+)/?",
    ),
    "amazon": (
        r"www\.amazon\.(?:com|co\.uk|co\.jp|sg|ca|com\.au|de)",
        r"/(?:[^/]+/)?dp/[0-9A-Z]{10}/?",
    ),
    "ebay": (r"www\.ebay\.(?:com|co\.uk|com\.hk|com\.au|ca|de)", r"/itm/(?:[^/]+/)?[0-9]{8,15}/?"),
}
COLORS = {
    "黑": "black",
    "黑色": "black",
    "蓝色": "blue",
    "藍色": "blue",
    "红色": "red",
    "紅色": "red",
}


def restated_item(query, words):
    """Prefer a fully specified item over modifiers from a rejected voice caption.

    Only an entire literal specification from the owner qualifies. A brand,
    material, pack or a more complex request must remain with the model.
    """
    text = unicodedata.normalize("NFKC", words).strip(" .!?。！？")
    item = re.fullmatch(r".*?(?:[帮幫]我)?(?:查找|找|搜|[买買])\s*(.+)", text)
    if not item:
        return query
    phrase = re.sub(r"加大[码碼号號]", "XL", item[1])
    phrase = re.sub(r"短袖$", "短袖T恤", phrase)
    parsed = apparel(phrase)
    if not parsed or not (parsed.quantity and parsed.color and parsed.size):
        return query
    if not query.color or not query.size:
        return query
    if not re.search(r"短袖|t[\s-]?(?:shirts?|[恤裇])|tees?", query.product, re.I):
        return query
    return query.model_copy(update={"product": "短袖T恤" if "短袖" in phrase else "T恤"})


def link(source, query):
    words = " ".join(v for v in (query.product, query.color, query.size) if v)
    if source == "hktvmall":
        return "https://www.hktvmall.com/hktv/zh/search_a?" + urlencode({"keyword": words})
    if source not in SEARCH:
        return None
    base, key = SEARCH[source]
    return base + "?" + key + "=" + quote(words, safe="")


def variant(query, title):
    if (pack_size(query.product) or 1) != (pack_size(title) or 1):
        return False
    required = capacities(" ".join(x or "" for x in (query.product, query.size)))
    if required and required != capacities(title):
        return False
    for field, word in (("color", query.color), ("size", query.size)):
        if word and not capacities(word):
            if field == "color":
                word = re.sub(r"^only\s+|\s+only$", "", word, flags=re.I)
            value = option_value(field, COLORS.get(word, word))
            if field == "color" and re.fullmatch(r"(?:solid|plain|all|pure)[ -]white", value, re.I):
                value = "White"
            pattern = (
                r"(?:XL|X[ -]Large|Extra Large)"
                if field == "size" and value == "XL"
                else re.escape(value)
            )
            if field == "size" and re.fullmatch(r"\d+\s*ml", word, re.I):
                pattern = re.match(r"\d+", word)[0] + r"\s*ml"
            if not re.search(r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])", title, re.I):
                return False
            if (
                field == "color"
                and value == "White"
                and re.search(r"(?:solid|plain|pure|all|[纯純])", word, re.I)
                and (
                    not re.search(
                        r"\b(?:solid|plain|pure)\b|\ball[ -]white\b|[纯純]白", title, re.I
                    )
                    or re.search(
                        r"\b(?:off[ -]?white|striped|stripes|patterned|polka dots?|graphic|printed|multicolou?r|floral|ivory|cream)\b",
                        title,
                        re.I,
                    )
                )
            ):
                return False
    return True


def named_market(offers, site, region):
    found = []
    for row in offers:
        item = listing(row["url"])
        if item and (item.site, item.market, item.currency) == (site, region, row["currency"]):
            found.append({**row, **item.facts(), "url": item.url, "basis": "catalog"})
    return found


def offers(api, source, query):
    if source not in {*MARKETS, "retail"}:
        return []
    args = {"q": query.product, "limit": 20}
    if source != "retail":
        args["platform"] = source
    result = api.read("omni_search_catalog", args)
    echo = result.get("query")
    if (
        result.get("ok") is not True
        or result.get("authMode") != "public"
        or not isinstance(result.get("results"), list)
        or not isinstance(echo, dict)
        or echo.get("q") != query.product
        or echo.get("platform") != args.get("platform")
    ):
        raise DomainError("SITE_UNAVAILABLE", 502)
    found = {}
    for item in result["results"][:20]:
        if (
            not isinstance(item, dict)
            or item.get("catalogStatus") != "active"
            or item.get("inStock") is False
        ):
            continue
        title = clean_text(item.get("title"), 260)
        seller = item.get("merchant")
        shop = clean_text(seller.get("name"), 90) if isinstance(seller, dict) else None
        if not shop or not title or not variant(query, title):
            continue
        stock = item.get("inventoryQuantity")
        if type(stock) is int and stock < query.quantity:
            continue
        places = item.get("marketplaceOffers")
        if not isinstance(places, list):
            continue
        for offer in places[:12]:
            if not isinstance(offer, dict):
                continue
            market = clean_text(offer.get("platform"), 20)
            if market not in MARKETS or source not in ("retail", market):
                continue
            url = destination(offer.get("buyUrl"))
            host, path = MARKETS[market]
            if (
                not url
                or url.query
                or not re.fullmatch(host, url.hostname)
                or not re.fullmatch(path, url.path)
            ):
                continue
            country = clean_text(offer.get("country"), 2)
            currency = clean_text(offer.get("currency"), 3)
            unit = minor(offer.get("price"))
            if not unit or currency not in {
                "USD",
                "GBP",
                "CNY",
                "HKD",
                "SGD",
                "AUD",
                "EUR",
                "MYR",
                "THB",
                "PHP",
                "CAD",
            }:
                continue
            # Unknown delivery and tax remain outside this merchandise subtotal.
            found.setdefault(
                url.geturl(),
                dict(
                    title=title,
                    seller=shop,
                    platform=SITES[market][0],
                    market=country,
                    unit_minor=unit,
                    total_minor=unit * query.quantity,
                    currency=currency,
                    url=url.geturl(),
                ),
            )
    # Never claim the smallest number across currencies is the best deal.
    return sorted(found.values(), key=lambda x: (x["currency"], x["total_minor"]))[:8]
