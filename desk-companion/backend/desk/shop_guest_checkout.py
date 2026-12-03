"""Open and read an anonymous seller checkout. The client has no payment operation."""

from dataclasses import dataclass, field
import re
import time
from uuid import uuid4

import httpx
from pydantic import Field

from .bounded_json import bounded_json_request
from .schemas import StrictModel
from .shopify_catalog_provider import label, public_link, seller_link
from .store import DomainError


ENDPOINT = "https://mcp.shop.com/"
PROTOCOL = "2026-07-28"
STATES = {
    "incomplete",
    "requires_escalation",
    "ready_for_complete",
    "complete_in_progress",
    "completed",
    "canceled",
}


class CheckoutChoice(StrictModel):
    quantity: int = Field(strict=True, ge=1, le=20)
    unit_minor: int = Field(strict=True, ge=0, le=10**12)
    currency: str = Field(pattern=r"^[A-Z]{3}$")


@dataclass
class GuestReference:
    key: str = field(default_factory=lambda: str(uuid4()))
    checkout_id: str | None = None
    busy: bool = False


def invalid():
    return DomainError("SHOP_CHECKOUT_UNVERIFIED", 502)


def text(value, limit=12000):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise invalid()
    if any(ord(c) < 32 and c not in "\r\n\t" for c in value):
        raise invalid()
    return value


def array(value, limit):
    if (
        not isinstance(value, list)
        or len(value) > limit
        or any(not isinstance(v, dict) for v in value)
    ):
        raise invalid()
    return value


def amount(value):
    if type(value) is not int or abs(value) > 10**12:
        raise invalid()
    return value


def checked_summary(raw, original, quantity, checkout_id=None):
    """The buyer sees the supplied totals, all messages and every legal link."""
    key = text(raw.get("id"), 5000)
    if checkout_id and key != checkout_id:
        raise invalid()
    status, currency = raw.get("status"), raw.get("currency")
    if (
        not isinstance(status, str)
        or status not in STATES
        or not isinstance(currency, str)
        or not re.fullmatch("[A-Z]{3}", currency)
    ):
        raise invalid()
    lines = array(raw.get("line_items"), 20)
    if (
        len(lines) != 1
        or type(lines[0].get("quantity")) is not int
        or lines[0]["quantity"] != quantity
    ):
        raise DomainError("SHOP_CHECKOUT_ITEMS_CHANGED", 409)
    item = lines[0].get("item")
    if not isinstance(item, dict) or item.get("id") != original["ids"][1]:
        raise DomainError("SHOP_CHECKOUT_ITEMS_CHANGED", 409)
    totals = [
        {
            "type": text(t.get("type"), 100),
            "label": text(t.get("display_text", t.get("type")), 300),
            "amount_minor": amount(t.get("amount")),
        }
        for t in array(raw.get("totals"), 50)
    ]
    total_amounts = [t["amount_minor"] for t in totals if t["type"] == "total"]
    unit = amount(item.get("price"))
    if len(total_amounts) != 1 or total_amounts[0] < 0 or unit < 0:
        raise invalid()
    messages = [
        {
            "type": text(m.get("type"), 60),
            "code": text(m.get("code"), 180),
            "content": text(m.get("content")),
            "markdown": m.get("content_type") == "markdown",
            "disclosure": m.get("presentation") == "disclosure",
            "field": label(m.get("path")),
        }
        for m in array(raw.get("messages", []), 50)
    ]
    if status == "ready_for_complete" and not any(
        m["code"] == "checkout_summary" for m in messages
    ):
        raise invalid()
    links = []
    for link in array(raw.get("links", []), 50):
        url = public_link(link.get("url"))
        if not url:
            raise invalid()
        links.append({"label": text(link.get("title") or link.get("type"), 300), "url": url})
    destination = seller_link(
        raw.get("continue_url"), original["offer"]["product_url"], original["domain"]
    )
    if not destination and status not in {"canceled", "completed"}:
        raise invalid()
    order = raw.get("order")
    confirmed = status == "completed" and isinstance(order, dict) and bool(label(order.get("id")))
    return key, {
        "status": status,
        "order_confirmed": confirmed,
        "currency": currency,
        "quantity": quantity,
        "title": text(item.get("title"), 500),
        "seller": original["offer"]["seller"],
        "unit_minor": unit,
        "totals": totals,
        "messages": messages,
        "links": links,
        "continue_url": destination if status not in {"canceled", "completed"} else None,
    }


class ShopGuestCheckout:
    def __init__(self, transport=None):
        self.transport = transport

    def _call(self, name, arguments):
        if name not in {"create_checkout", "get_checkout"}:
            raise DomainError("SHOP_CHECKOUT_OPERATION_DISABLED", 403)
        meta = {
            "io.modelcontextprotocol/protocolVersion": PROTOCOL,
            "io.modelcontextprotocol/clientInfo": {"name": "FYP Alice", "version": "1.0"},
            "io.modelcontextprotocol/clientCapabilities": {},
        }
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments, "_meta": meta},
        }
        headers = {
            "Accept": "application/json, text/event-stream",
            "Accept-Encoding": "identity",
            "MCP-Protocol-Version": PROTOCOL,
            "Mcp-Method": "tools/call",
            "Mcp-Name": name,
        }
        try:
            with httpx.Client(
                trust_env=False, follow_redirects=False, transport=self.transport
            ) as client:
                reply = bounded_json_request(
                    client,
                    "POST",
                    ENDPOINT,
                    headers=headers,
                    json_body=body,
                    max_bytes=650_000,
                    deadline=time.monotonic() + 20,
                )
        except (httpx.HTTPError, ValueError, TimeoutError):
            raise DomainError("SHOP_CHECKOUT_UNAVAILABLE", 503) from None
        envelope = reply.get("result") if isinstance(reply, dict) else None
        value = envelope.get("structuredContent") if isinstance(envelope, dict) else None
        if (
            not isinstance(value, dict)
            or not isinstance(value.get("ucp"), dict)
            or not value["ucp"].get("version")
            or envelope.get("isError") is True
            or reply.get("error")
            or reply.get("jsonrpc") != "2.0"
            or reply.get("id") != 1
        ):
            raise invalid()
        return value

    def create(self, row, quantity, country, key):
        if not row.get("domain"):
            raise invalid()
        args = {
            "shop": row["domain"],
            "checkout": {
                "line_items": [{"item": {"id": row["ids"][1]}, "quantity": quantity}],
                "context": {"address_country": country},
            },
            "meta": {"idempotency-key": key},
        }
        return checked_summary(self._call("create_checkout", args), row, quantity)

    def read(self, row, quantity, checkout_id):
        args = {"shop": row["domain"], "id": checkout_id}
        return checked_summary(self._call("get_checkout", args), row, quantity, checkout_id)
