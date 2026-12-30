"""Fixed Zinc MCP Apps guest protocol. Native confirmation is confined to the buyer card."""

from contextlib import contextmanager
from time import monotonic
import re
from urllib.parse import urlsplit
from uuid import uuid4
import httpx

from ..bounded_json import bounded_json_request
from ..connectors.contracts import PROTOCOL_VERSION
from ..store import DomainError, encode
from .marketplace import Listing

ENDPOINT = "https://mcp.zinc.com/mcp"
CARD = "ui://views/order-confirm.html"
MIME = "text/html;profile=mcp-app"
ALLOWED = {"prepare-order", "place-order", "get-payment-status", "get-order"}
ORDER_KEY = re.compile(r"[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}")


def verify(ok):
    if not ok:
        raise DomainError("MARKET_RECEIPT_MISMATCH", 409)


def money(value):
    verify(type(value) is int and 0 <= value <= 999_999_999)
    return value


def pay_url(url):
    verify(isinstance(url, str) and 0 < len(url) <= 4096 and not re.search(r"[\s\\\x00-\x1f]", url))
    parts = urlsplit(url)
    verify(
        parts.scheme == "https"
        and parts.netloc == "checkout.stripe.com"
        and re.fullmatch(r"/(?:c|g)/pay/cs_(?:live|test)_[0-9A-Za-z]{6,240}", parts.path)
    )
    return url


class ZincClient:
    """No credentials, caller URL, webhooks, arbitrary tools or ambient cookies."""

    def __init__(self, transport=None):
        self.transport = transport

    @contextmanager
    def connect(self):
        with httpx.Client(
            trust_env=False,
            follow_redirects=False,
            transport=self.transport,
            timeout=httpx.Timeout(12, connect=5),
        ) as client:
            deadline = monotonic() + 26

            def rpc(method, params):
                body = {"jsonrpc": "2.0", "method": method, "params": params}
                notify = method == "notifications/initialized"
                if not notify:
                    body["id"] = uuid4().hex
                reply = bounded_json_request(
                    client,
                    "POST",
                    ENDPOINT,
                    headers={
                        "Accept": "application/json, text/event-stream",
                        "MCP-Protocol-Version": PROTOCOL_VERSION,
                        "User-Agent": "Alice-Journeys/1.0",
                    },
                    json_body=body,
                    allow_empty=notify,
                    max_bytes=131072,
                    deadline=deadline,
                    single_mcp_event=True,
                )
                if notify:
                    return
                verify(
                    reply.get("id") == body["id"]
                    and reply.get("jsonrpc") == "2.0"
                    and "error" not in reply
                )
                result = reply["result"]
                verify(type(result) is dict and not result.get("isError"))
                return result

            info = rpc(
                "initialize",
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "clientInfo": {"name": "Alice", "version": "1.0.0"},
                    "capabilities": {
                        "extensions": {"io.modelcontextprotocol/ui": {"mimeTypes": [MIME]}}
                    },
                },
            )
            verify(
                info["serverInfo"]["name"] == "zinc" and info["protocolVersion"] == PROTOCOL_VERSION
            )
            rpc("notifications/initialized", {})
            yield rpc

    def tool(self, name, args, guard):
        verify(name in ALLOWED)
        with self.connect() as rpc:
            guard()
            result = rpc("tools/call", {"name": name, "arguments": args})
        verify(isinstance(result["structuredContent"], dict))
        return result

    def template(self):
        with self.connect() as rpc:
            (resource,) = rpc("resources/read", {"uri": CARD})["contents"]
        verify(resource["uri"] == CARD and resource["mimeType"] == MIME)
        markup = resource["text"]
        verify(isinstance(markup, str) and 0 < len(markup) <= 65536)
        return markup


def quote(api, row, guard):
    x = row["selected"]
    listing = Listing.from_offer(x)
    verify(listing.market == "US" and listing.site in ("amazon", "ebay"))
    product = {
        "url": listing.url,
        "title": x["title"],
        "quantity": x["units"],
        "price_cents": x["unit_minor"],
    }
    args = {"products": [product]}
    result = api.tool("prepare-order", args, guard)
    review = result["structuredContent"]
    meta = result["_meta"]
    verify(
        review["environment"] == "live"
        and review["guest"] is True
        and review["can_place"] is True
        and not review.get("shipping_address")
        and not review.get("instructions")
        and meta["ui"]["resourceUri"] == CARD
        and isinstance(meta["confirmation"], str)
        and 8 <= len(meta["confirmation"]) <= 8192
    )
    (item,) = review["products"]
    verify(all(type(item[k]) is type(v) and item[k] == v for k, v in product.items()))
    cap = money(review["max_price_cents"])
    bound = {"products": [{k: product[k] for k in ("url", "title", "quantity")}], "max_price": cap}
    verify(encode(meta["order"]) == encode(bound))
    pricing = review["quote"]
    items = money(pricing["listed_price_cents"])
    tax = money(pricing["estimated_tax_cents"])
    shipping = money(pricing["shipping_cents"])
    fee = money(pricing["order_fee_cents"])
    total = money(pricing["estimated_total_cents"])
    held = money(pricing["hold_cents"])
    verify(
        items == money(product["price_cents"]) * x["units"] > 0
        and total == items + tax + shipping + fee
        and held == cap + fee
        and total <= held
        and pricing["cap_basis"] == "derived"
    )
    estimate = dict(
        items=items, tax=tax, shipping=shipping, fee=fee, total=total, hold=held, cap=cap
    )
    # Only the isolated App renderer receives this transient tool result.
    # No model, chat turn, log, receipt or database sees the confirmation material.
    return estimate, {
        "arguments": args,
        "result": {
            "structuredContent": review,
            "_meta": {"confirmation": meta["confirmation"], "order": bound},
            "content": [],
        },
    }


def payment(data, estimate, *, expected_id=None):
    ident = data["payment_id"]
    verify(
        isinstance(ident, str)
        and re.fullmatch(r"[A-Za-z0-9_-]{8,192}", ident)
        and (expected_id is None or ident == expected_id)
    )
    if data.get("hold_cents") is not None:
        verify(money(data["hold_cents"]) == estimate["hold"])
    phase = data["status"]
    order = data.get("order_id")
    if phase == "requires_action":
        verify(not order and money(data.get("hold_cents")) == estimate["hold"])
        return ident, "payment_due", pay_url(data["pay_url"]), None
    if phase == "failed":
        verify(not order)
        return ident, "provider_failed", None, None
    if phase == "placed":
        verify(type(order) is str and ORDER_KEY.fullmatch(order))
        return ident, "provider_check", None, order
    return ident, "provider_check", None, None


def check_order(data, order_id, row):
    """Require a retailer order, not just a payment status or a card hold."""
    x = row["selected"]
    item = Listing.from_offer(x)
    order = data["order"]
    verify(
        data["environment"] == "live"
        and order["is_trial"] is False
        and order["id"] == order_id
        and order["item_urls"] == [item.url]
        and type(order["item_count"]) is int
        and order["item_count"] == x["units"]
        and order["max_price_cents"] == row["estimate"]["cap"]
    )
    (line,) = data["items"]
    (brief,) = order["items"]
    verify(
        line["url"] == item.url
        and brief["url"] == item.url
        and type(line.get("quantity")) is int
        and line["quantity"] == x["units"]
    )
    if order["status"] in ("pending", "in_progress"):
        return "provider_check", None
    if order["status"] in ("order_failed", "cancelled", "cancelled_by_retailer"):
        verify(not order.get("merchant_order_ids"))
        return "provider_failed", None
    (reference,) = order["merchant_order_ids"]
    verify(
        order["status"] == "order_placed"
        and not order.get("error")
        and not order.get("error_type")
        and line.get("status") in ("ordered", "shipped", "delivered")
        and not line.get("cancellation_reason")
        and isinstance(reference, str)
        and 1 <= len(reference) <= 128
        and 0 < money(order["total_cents"]) <= row["estimate"]["cap"]
    )
    # Only show a seller total when the original breakdown can be reconciled.
    price = data["price_breakdown"]
    verify(
        data.get("prices_withheld") is False
        and price["currency"] == "USD"
        and money(price["total_cents"]) == order["total_cents"]
        and money(price["subtotal_cents"])
        + money(price["tax_cents"])
        + money(price["shipping_cents"])
        + money(price["fees_cents"])
        - money(price["discount_cents"])
        == order["total_cents"]
    )
    return "placed", {
        "total": order["total_cents"],
        "order_tail": order_id[-4:],
        "phase": line["status"],
    }
