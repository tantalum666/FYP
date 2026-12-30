"""Opt-in, loopback-only WooCommerce shop with the official Dummy Payments gateway."""

from contextlib import contextmanager
import hashlib
import html
import os
from pathlib import Path
import re

import httpx

from ..shop_checkout.provider import BILLING
from ..catalog_keywords import apparel
from ..store import DomainError
from .public import clean_text
from .retail import variant

BASE = "http://127.0.0.1:18995/wp-json/"
STORE = "wc/store/v1/"


def checked(valid):
    if not valid:
        raise DomainError("SITE_UNVERIFIED", 502)


def number(value):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9]\d{0,8}", value):
        raise DomainError("SITE_UNVERIFIED", 502)
    return int(value)


def apparel_words(product_name):
    term = re.sub(
        r"(?i)(?:short[ -]sleeve[d]?|短袖)\s*(?:t[ -]?(?:shirts?|[恤裇])|shirts?|tees?)",
        "T-shirt",
        product_name,
    )
    term = re.sub(r"(?i)短袖|t[\s-]?[恤裇]", "T-shirt", term)
    term = re.sub(r"(?i)\b(?:solid|plain)[ -]white\b", "pure white", term)
    return term


def search_term(product_name):
    """Broaden recognised category synonyms, never a different style or pack."""
    term = apparel_words(product_name)
    if apparel(term):
        return "T-shirt"
    if re.fullmatch(
        r"(?i)(?:(?:\d+\s*(?:gb|tb))\s*)?(?:U\s*[盘盤]|[随隨]身碟|USB[ -]?(?:flash[ -]?)?(?:drives?|sticks?))(?:\s*\d+\s*(?:gb|tb))?",
        term,
    ):
        return "USB flash drive"
    return term


def product(row, query):
    if not isinstance(row, dict) or row.get("type") != "simple":
        return None
    sku = clean_text(row.get("sku"), 80)
    title = clean_text(html.unescape(row.get("name") or ""))
    # A voice call can keep a colour or size in the item name. Both this
    # evidence and any separately requested attributes must match.
    embedded = apparel(apparel_words(query.product))
    if embedded and not variant(
        query.model_copy(update={"color": embedded.color, "size": embedded.size}), title
    ):
        return None
    if (
        not title
        or not re.fullmatch(r"DEMO-[A-Z0-9-]+", sku)
        or type(row.get("id")) is not int
        or row["id"] <= 0
        or row.get("is_in_stock") is not True
        or row.get("is_purchasable") is not True
        or not variant(query, title)
    ):
        return None
    prices = row["prices"]
    checked(prices["currency_code"] == "HKD" and prices["currency_minor_unit"] == 2)
    unit = number(prices["price"])
    return dict(
        title=title,
        sku=sku,
        product=row["id"],
        units=query.quantity,
        unit_minor=unit,
        total_minor=unit * query.quantity,
        currency="HKD",
        seller="WooCommerce",
    )


def matches(order, offer):
    return (
        type(order.get("total_minor")) is int
        and type(order.get("units")) is int
        and type(order.get("product")) is int
        and all(
            order.get(k) == offer[k] for k in ("product", "sku", "units", "currency", "total_minor")
        )
    )


class WooDemo:
    def __init__(self):
        self.path = os.getenv("DESK_WOO_DEMO_FILE")
        self.transport = None

    def key(self):
        if not self.path:
            raise DomainError("SITE_DEMO_DISABLED", 409)
        p = Path(self.path)
        if (
            not p.is_absolute()
            or not p.is_file()
            or p.is_symlink()
            or p.stat().st_uid != os.getuid()
            or p.stat().st_mode & 0o077
        ):
            raise DomainError("SITE_DEMO_DISABLED", 409)
        key = p.read_text().strip()
        if not re.fullmatch(r"[\w-]{40,100}", key, flags=re.ASCII):
            raise DomainError("SITE_DEMO_DISABLED", 409)
        return key

    def binding(self):
        return hashlib.sha256((BASE + self.key()).encode()).hexdigest()

    @contextmanager
    def shop(self, binding):
        secret = self.key()
        checked(hashlib.sha256((BASE + secret).encode()).hexdigest() == binding)
        with httpx.Client(
            base_url=BASE,
            transport=self.transport,
            follow_redirects=False,
            trust_env=False,
            timeout=12,
        ) as c:
            auth = {"X-Alice-Demo-Key": secret}
            info = c.get("alice-demo/v1/status", headers=auth).raise_for_status().json()
            checked(
                info.get("test_only") is True
                and info.get("gateway") == "dummy"
                and info.get("currency") == "HKD"
            )
            yield c, auth

    def offers(self, query, binding):
        term = search_term(query.product)
        with self.shop(binding) as (c, _):
            rows = (
                c.get(STORE + "products", params={"search": term, "per_page": 20})
                .raise_for_status()
                .json()
            )
            checked(isinstance(rows, list))
            out = [o for row in rows if (o := product(row, query))]
            return sorted(out, key=lambda x: x["total_minor"])[:8]

    @staticmethod
    def cart(c, offer):
        response = c.get(STORE + "cart").raise_for_status()
        token = response.headers["Cart-Token"]
        checked(bool(token) and not response.json()["items"])
        headers = {"Cart-Token": token}
        data = (
            c.post(
                STORE + "cart/add-item",
                headers=headers,
                json={"id": offer["product"], "quantity": offer["units"]},
            )
            .raise_for_status()
            .json()
        )
        totals = data["totals"]
        (item,) = data["items"]
        checked(
            data["needs_shipping"] is False
            and data["payment_methods"] == ["dummy"]
            and totals["currency_code"] == "HKD"
            and totals["currency_minor_unit"] == 2
            and item["id"] == offer["product"]
            and item["sku"] == offer["sku"]
            and item["quantity"] == offer["units"]
            and number(totals["total_price"]) == offer["total_minor"]
            and number(item["prices"]["price"]) == offer["unit_minor"]
        )
        return headers

    def recheck(self, query, offer, binding):
        with self.shop(binding) as (c, _):
            item = c.get(STORE + "products/" + str(offer["product"])).raise_for_status().json()
            current = product(item, query)
            checked(
                current
                and current["sku"] == offer["sku"]
                and current["product"] == offer["product"]
            )
            self.cart(c, current)
            return current

    def submit(self, row, guard):
        offer = row["selected"]
        with self.shop(row["binding"]) as (c, auth):
            headers = self.cart(c, offer)
            headers.update(
                auth,
                **{
                    "X-Alice-Reference": row["reference"],
                    "X-Alice-Sku": offer["sku"],
                    "X-Alice-Units": str(offer["units"]),
                    "X-Alice-Product": str(offer["product"]),
                    "X-Alice-Total": str(offer["total_minor"]),
                },
            )
            guard()
            # No payment credentials. The shop refuses real gateways, shipping and mail.
            c.post(
                STORE + "checkout",
                headers=headers,
                json={
                    "billing_address": {**BILLING, "email": "demo@store.invalid"},
                    "payment_method": "dummy",
                    "payment_data": [],
                },
            ).raise_for_status()

    def receipt(self, row):
        with self.shop(row["binding"]) as (c, auth):
            data = (
                c.get("alice-demo/v1/orders/" + row["reference"], headers=auth)
                .raise_for_status()
                .json()
            )
            checked(
                data.get("found") is True
                and data.get("reference") == row["reference"]
                and data.get("gateway") == "dummy"
                and data.get("paid") is True
                and type(data.get("id")) is int
                and data["id"] > 0
                and data.get("status") in {"processing", "completed"}
                and matches(data, row["selected"])
            )
            return {"number": str(data["id"]), "paid": True}
