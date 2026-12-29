"""Read current offers from the official Shopify Global Catalog MCP endpoint."""

from dataclasses import dataclass
from decimal import Decimal
from urllib.parse import unquote, urlsplit
import ipaddress
import re
import time
import unicodedata

import httpx
from pydantic import Field, field_validator

from .bounded_json import bounded_json_request
from .preference_scope import no_defaults
from .schemas import StrictModel
from .store import DomainError


ENDPOINT = "https://catalog.shopify.com/api/ucp/mcp"
IMAGE_ROOT = "https://cdn.shopify.com/s/files/"
PROFILE = "https://cdn.jsdelivr.net/gh/tantalum666/FYP@07ad3b77b73210cefd6db269b493ce7b2d1d4a1a/desk-companion/integrations/shopify/agent-profile.json"
VERSION = "2026-08-25"
PUBLIC_HOST = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", re.I)
CURRENCIES = {
    "HKD",
    "USD",
    "GBP",
    "EUR",
    "CNY",
    "JPY",
    "CAD",
    "AUD",
    "NZD",
    "SGD",
    "TWD",
    "KRW",
    "CHF",
    "MYR",
    "THB",
}
DENIED = re.compile(
    r"https?://|@[\w.-]+|(?:\d[ -]?){13,19}|身份证|身份證|护照号|護照號|证件号|"
    r"(?:送[到至往]|收[货貨]地址|[电電][话話](?:号[码碼])?|手机[号號]|手機[号號]|收件人|聯絡方式|联系方式)|"
    r"\b(?:ship(?:ping)? to|deliver to|my (?:address|phone)|passport (?:no|number)|"
    r"(?:tel(?:ephone)?|mobile)\s*[:+\d]|\d{1,6}\s+[\w .'-]+\s+(?:street|road|avenue|lane|drive)\b)|"
    r"[+]\d{1,3}[ ()-]*\d{3,4}[ -]?\d{4,8}",
    re.I,
)


def money_unit(currency):
    return Decimal(1) if currency in {"JPY", "KRW"} else Decimal("0.01")


class CatalogQuery(StrictModel):
    skip_defaults: bool | None = no_defaults(item=True)
    query: str = Field(
        min_length=1, max_length=150, description="Only product keywords supplied by the buyer."
    )
    country: str = Field(default="HK", pattern=r"^[A-Z]{2}$")
    currency: str = Field(default="HKD", pattern=r"^[A-Z]{3}$")
    max_unit_minor: int | None = Field(
        default=None, strict=True, gt=0, le=10**9, description="Explicit per-item limit in currency minor units.",
    )
    max_total_minor: int | None = Field(
        default=None, strict=True, gt=0, le=10**10,
        description="Budget for the entire quantity in minor units. Shipping and taxes still need checkout.",
    )
    quantity: int | None = Field(default=None, strict=True, ge=1, le=99)
    test_checkout: bool | None = Field(
        default=None, strict=True,
        description="True only when the buyer requests a test payment. This flag stays on the desk.",
    )
    color: str | None = Field(default=None, min_length=1, max_length=50)
    size: str | None = Field(default=None, min_length=1, max_length=50)

    def unit_limit(self, quantity=None):
        bounds = []
        if self.max_unit_minor is not None:
            bounds.append(self.max_unit_minor)
        if self.max_total_minor is not None:
            bounds.append(self.max_total_minor // (quantity or self.quantity or 1))
        return min(bounds, default=None)

    def within_budget(self, offer, quantity=None):
        limit = self.unit_limit(quantity)
        return limit is None or (offer["currency"] == self.currency and offer["amount_minor"] <= limit)

    @field_validator("query", "color", "size")
    @classmethod
    def product_only(cls, value):
        if value is None:
            return None
        text = " ".join(value.split())
        # The street-address guard also sees "128 GB USB flash drive" as
        # a house number on a street called GB USB Flash Drive. Join only
        # storage units immediately followed by a specific device description.
        screening = re.sub(
            r"\b(\d{1,4}) (GB|TB)(?= (?:(?:USB|flash|thumb|hard|solid[- ]state|SSD|external|[23]\.[012]) ){1,5}drive\b)",
            r"\1\2", text, flags=re.I,
        )
        if (
            not text
            or DENIED.search(screening)
            or any(unicodedata.category(c).startswith("C") for c in text)
        ):
            raise ValueError("Use product keywords and leave out personal or payment details.")
        return text

    @field_validator("currency")
    @classmethod
    def known_currency(cls, value):
        if value not in CURRENCIES:
            raise ValueError("Unsupported catalogue display currency")
        return value


TOOL = {
    "name": "public_shop_search",
    "description": "Search and compare Shopify merchants. Send only product keywords, market, quantity, color, size and explicit budget. Distinguish a total budget for all items from a per-unit budget. Use English option labels. Delivery and tax require a separate quote. This search cannot place an order.",
    "parameters": CatalogQuery.model_json_schema(),
}


def public_link(value):
    if (
        not isinstance(value, str)
        or len(value) > 5000
        or "\\" in value
        or any(ord(c) < 33 or ord(c) == 127 for c in value)
    ):
        return None
    try:
        url = urlsplit(value)
        host = url.hostname
        if (
            url.scheme != "https"
            or not host
            or url.username is not None
            or url.password is not None
            or url.port not in {None, 443}
            or not PUBLIC_HOST.fullmatch(host)
            or host.split(".")[-1]
            in {"test", "invalid", "local", "localhost", "internal", "onion", "arpa"}
        ):
            return None
        try:
            ipaddress.ip_address(host)
        except ValueError:
            return (
                value  # Keep original Shopify product, checkout and attribution parameters intact.
            )
    except ValueError:
        return None
    return None


def label(value):
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > 300
        or any(unicodedata.category(c).startswith("C") for c in value)
    ):
        return None
    return value.strip()


def seller_link(value, product_url, merchant_host=None):
    link = public_link(value)
    if not link:
        return None
    destination = urlsplit(link).hostname
    if destination in {urlsplit(product_url).hostname, merchant_host} or any(
        destination == base or destination.endswith("." + base)
        for base in ("shopify.com", "myshopify.com", "shop.app", "shop.com")
    ):
        return link
    return None


_ATTRIBUTE = {
    "color": "color", "colour": "color", "颜色": "color", "顏色": "color",
    "size": "size", "尺码": "size", "尺碼": "size", "尺寸": "size",
    "internal storage capacity": "capacity", "storage capacity": "capacity",
    "capacity": "capacity", "容量": "capacity", "存储容量": "capacity", "儲存容量": "capacity",
}
_FLASH_STORAGE = re.compile(
    r"u\s*[盘盤]|[随隨]身碟|[储儲]存卡|存[储儲]卡|[记記][忆憶]卡|"
    r"\b(?:usb(?:[- ]?(?:type[- ]?)?[ac])?|flash drive|thumb drive|pen drive|memory (?:card|stick)|(?:micro)?sd(?: card)?)\b",
    re.I,
)
_CAPACITY = re.compile(r"(?<![\d.])([1-9]\d{0,5})\s*([gmt]b)(?![a-z]|\s*/\s*s)", re.I)


def capacities(text):
    return {n + unit.upper() for n, unit in _CAPACITY.findall(unicodedata.normalize("NFKC", text))}


def requested_storage(query):
    if not _FLASH_STORAGE.search(query.query):
        return None
    sizes = capacities(query.query + " " + (query.size or ""))
    return next(iter(sizes)) if len(sizes) == 1 else None


def variant_options(raw):
    options = raw.get("options")
    if not isinstance(options, list):
        return {}
    selected = {}
    for option in options:
        if not isinstance(option, dict):
            continue
        field = _ATTRIBUTE.get((label(option.get("name")) or "").casefold())
        value = label(option.get("label"))
        if not field or not value:
            continue
        if field in selected and option_value(field, selected[field]).casefold() != option_value(field, value).casefold():
            # A translated duplicate is possible, but a conflicting option
            # cannot be silently resolved by whichever field appeared last.
            return None
        selected[field] = value
    return selected


def option_value(name, value):
    normalized = unicodedata.normalize("NFKC", value).casefold().strip()
    if name == "size" and normalized in {"xl", "x-large", "x large", "extra large"}:
        return "XL"
    if name == "color" and normalized in {"白", "白色", "纯白", "純白", "纯白色", "純白色", "pure white", "white"}:
        return "White"
    return unicodedata.normalize("NFKC", value).strip()


def filter_attributes(query):
    # The catalogue applies filters before we can inspect a variant. Send the
    # same canonical option that we will verify on both read paths.
    attributes = []
    for name in ("color", "size"):
        value = getattr(query, name)
        if not value or (name == "size" and requested_storage(query) and capacities(value)):
            continue
        attributes.append({"name": name.title(), "values": [option_value(name, value)]})
    return attributes


_SHIRT = re.compile(
    r"\b(?:t[\s‐‑–-]?shirts?|tees?)(?:\b|(?-i:(?<=[a-z])(?=[A-Z])))|t\s*[恤裇]|[tＴ]シャツ|티셔츠", re.I,
)
_USB_DRIVE = re.compile(
    r"u\s*[盘盤]|[随隨]身碟|\b(?:(?:flash|thumb|pen|jump)[ -]?drives?|"
    r"usb(?:[- .\d]+| (?:type[- ]?)?[ac] )?(?:flash|sticks?|drives?)|cl[ée]s? usb)\b",
    re.I,
)
_MULTIPACK = re.compile(
    r"(?<![a-z0-9])(\d{1,2})[\s-]*(?:pack|pcs?|pieces?|pk)\b"
    r"|\bpack of (\d{1,2})\b|(\d{1,2})\s*件[装裝]", re.I,
)


def pack_size(text):
    match = _MULTIPACK.search(text)
    return int(next(filter(None, match.groups()))) if match else None


def matches_options(raw, query, product=None):
    values = variant_options(raw)
    if values is None:
        return False
    group = label(product.get("title")) if product is not None else None
    # Only make category claims that the seller's product itself supports.
    # A variant titled "White XL" or "128GB" cannot establish the product type.
    if product is not None:
        for kind in (_SHIRT, _USB_DRIVE):
            if kind.search(query.query) and not kind.search(group or ""):
                return False
    titles = [name for name in (group, label(raw.get("title"))) if name]
    if _SHIRT.search(query.query):
        # Two individually priced T-shirts are not two three-packs. Retain
        # explicit multipack searches without treating XL numbers as pack sizes.
        packs = {count for title in titles if (count := pack_size(title))}
        if (packs or {1}) != {pack_size(query.query) or 1}:
            return False
    if storage := requested_storage(query):
        # Marketplace titles may advertise several capacities while the
        # selected SKU is just one. A variant option is stronger evidence.
        specific = values.get("capacity")
        if not specific and capacities(values.get("size", "")):
            specific = values["size"]
        if capacities(specific or " ".join(titles)) != {storage}:
            return False
    return all(
        option_value(name, values.get(name, "")).casefold() == option_value(name, expected).casefold()
        for name in ("color", "size")
        if (expected := getattr(query, name)) is not None
        and not (name == "size" and storage and capacities(expected))
    )


def product_image(item):
    media = item.get("media")
    if not isinstance(media, list):
        return None
    for entry in media:
        if not isinstance(entry, dict) or entry.get("type") != "image":
            continue
        url = public_link(entry.get("url"))
        if not url or not url.startswith(IMAGE_ROOT):
            continue
        path = unquote(urlsplit(url).path)
        if "\\" in path or any(part in {".", ".."} for part in path.split("/")):
            continue
        if path.lower().endswith((".jpeg", ".jpg", ".png", ".webp", ".avif", ".gif")):
            return url
    return None


def merchant_variant(product, raw):
    if not isinstance(product, dict) or not isinstance(raw, dict):
        return None
    seller, price = raw.get("seller"), raw.get("price")
    if not isinstance(seller, dict) or not isinstance(price, dict):
        return None
    title, name, merchant = (
        label(product.get("title")),
        label(raw.get("title")),
        label(seller.get("name")),
    )
    keys = [label(obj.get("id")) for obj in (product, raw, seller)]
    product_url = public_link(raw.get("url"))
    value = price.get("amount")
    currency = price.get("currency")
    availability = raw.get("availability")
    stock = availability.get("available") if isinstance(availability, dict) else None
    if (
        not title
        or not merchant
        or not all(keys)
        or not product_url
        or type(value) is not int
        or not 0 <= value <= 10**12
        or not isinstance(currency, str)
        or currency not in CURRENCIES
    ):
        return None
    shop_url = public_link(seller.get("url"))
    checkout = seller_link(
        raw.get("checkout_url"), product_url, urlsplit(shop_url).hostname if shop_url else None
    )
    domain = seller.get("domain")
    if not isinstance(domain, str) or not re.fullmatch(
        r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.myshopify\.com", domain
    ):
        domain = None
    candidate = {
        "title": title,
        "variant": name or title,
        "seller": merchant,
        "product_url": product_url,
        "amount_minor": value,
        "currency": currency,
        "available": stock if type(stock) is bool else None,
    }
    if options := variant_options(raw):
        candidate["options"] = options
        if "color" in options and _SHIRT.search(title):
            candidate["pattern_unverified"] = True
    if isinstance(rating := raw.get("rating"), dict):
        value, count = rating.get("value"), rating.get("count")
        if (rating.get("scale_max") == 5 and type(value) in {int, float}
                and 0 <= value <= 5 and type(count) is int and count > 0):
            candidate["rating"] = {"value": value, "count": count}
    image = product_image(raw) or product_image(product)
    if image:
        candidate["image"] = image
    # The checkout URL is released to the buyer only following a current lookup of this exact seller and variant.
    return {"ids": tuple(keys), "offer": candidate, "checkout": checkout, "domain": domain}


PAGE_SIZE = 32
MAX_OFFERS = 512


@dataclass(frozen=True)
class CatalogPage:
    rows: list
    scanned: int
    cursor: str | None


class GlobalCatalog:
    def __init__(self, transport=None):
        self.transport = transport

    def call(self, name, payload):
        if name not in {"search_catalog", "get_product"}:
            raise DomainError("SHOPIFY_READ_ONLY", 403)
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": {"meta": {"ucp-agent": {"profile": PROFILE}}, "catalog": payload},
            },
        }
        try:
            with httpx.Client(
                trust_env=False,
                follow_redirects=False,
                transport=self.transport,
                headers={"Accept-Encoding": "identity"},
                timeout=httpx.Timeout(15, connect=5),
            ) as client:
                result = bounded_json_request(
                    client,
                    "POST",
                    ENDPOINT,
                    headers={
                        "Accept": "application/json, text/event-stream",
                        "User-Agent": "Alice-Journeys-Catalog/1",
                    },
                    json_body=request,
                    max_bytes=1_000_000,
                    deadline=time.monotonic() + 20,
                )
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 429:
                raise DomainError("SHOPIFY_RATE_LIMIT", 429) from None
            raise DomainError("SHOPIFY_CATALOG_UNAVAILABLE", 502) from None
        except (httpx.HTTPError, ValueError, TimeoutError):
            raise DomainError("SHOPIFY_CATALOG_UNAVAILABLE", 502) from None
        envelope = result.get("result") if isinstance(result, dict) else None
        data = envelope.get("structuredContent") if isinstance(envelope, dict) else None
        protocol = data.get("ucp") if isinstance(data, dict) else None
        if (
            not isinstance(protocol, dict)
            or result.get("jsonrpc") != "2.0"
            or result.get("id") != 1
            or result.get("error")
            or envelope.get("isError") is True
            or protocol.get("status") != "success"
            or protocol.get("version") != VERSION
        ):
            raise DomainError("SHOPIFY_CATALOG_UNVERIFIED", 502)
        return data

    @staticmethod
    def context(query, language):
        return {
            "address_country": query.country,
            "currency": query.currency,
            "language": "zh" if language == "zh" else "en",
        }

    def search(self, query, language):
        return self.search_page(query, language).rows

    def search_page(self, query, language, cursor=None):
        filters = {"available": True, "ships_to": {"country": query.country}}
        attributes = filter_attributes(query)
        if attributes:
            filters["attributes"] = attributes
        if (limit := query.unit_limit()) is not None:
            filters["price"] = {"max": limit}
        keywords = query.query
        if (storage := requested_storage(query)) and not capacities(keywords):
            keywords = f"{keywords} {storage}"
        data = self.call(
            "search_catalog",
            {
                "query": keywords,
                "context": self.context(query, language),
                "filters": filters,
                "view": "compact",
                "pagination": {"limit": PAGE_SIZE, **({"cursor": cursor} if cursor else {})},
            },
        )
        products = data.get("products")
        page = data.get("pagination", {})
        if not isinstance(products, list) or len(products) > PAGE_SIZE or not isinstance(page, dict):
            raise DomainError("SHOPIFY_CATALOG_UNVERIFIED", 502)
        if type(page.get("has_next_page", False)) is not bool:
            raise DomainError("SHOPIFY_CATALOG_UNVERIFIED", 502)
        next_cursor = page.get("cursor") if page.get("has_next_page") else None
        if page.get("has_next_page") and (
            not isinstance(next_cursor, str) or not next_cursor.strip()
            or len(next_cursor) > 8192 or next_cursor == cursor
        ):
            raise DomainError("SHOPIFY_CATALOG_UNVERIFIED", 502)
        seen = set()
        result = []
        for product in products:
            variants = product.get("variants") if isinstance(product, dict) else None
            if not isinstance(variants, list):
                continue
            sellers = set()
            for raw in variants:
                candidate = merchant_variant(product, raw)
                if (not candidate or candidate["ids"][1:] in seen
                        or candidate["ids"][2] in sellers):
                    continue
                if not matches_options(raw, query, product):
                    continue
                offer = candidate["offer"]
                if offer["available"] is not True:
                    continue
                if not query.within_budget(offer):
                    continue
                seen.add(candidate["ids"][1:])
                sellers.add(candidate["ids"][2])
                result.append(candidate)
        # Preserve relevance within each currency group and keep other sellers
        # from the same product cluster visible.
        result.sort(key=lambda item: item["offer"]["currency"] != query.currency)
        return CatalogPage(result, len(products), next_cursor)

    def inspect(self, selected, query, language):
        _, variant_id, seller_id = selected["ids"]
        data = self.call(
            "get_product",
            {
                "id": variant_id,
                "context": self.context(query, language),
                "filters": {"shops": [seller_id]},
                "view": "compact",
            },
        )
        product = data.get("product")
        if not isinstance(product, dict) or not isinstance(product.get("variants"), list):
            return None
        for raw in product["variants"]:
            item = merchant_variant(product, raw)
            if item and item["ids"][1:] == (variant_id, seller_id) and matches_options(raw, query, product):
                return item
        return None
