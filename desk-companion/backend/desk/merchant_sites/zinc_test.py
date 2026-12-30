"""Independent Zinc sandbox. No live key, marketplace login, real address, or card input."""

import hashlib
import os
from pathlib import Path
import re
from time import monotonic
from uuid import UUID

import httpx

from ..bounded_json import bounded_json_request
from ..store import DomainError
from .marketplace import Listing
from .request import SITES

BASE = "https://api.zinc.com"
# The documented sandbox example uses this fictional recipient and USD
# merchandise ceiling. The marketplace reference price is never converted.
EXAMPLE_SHIPPING = dict(
    first_name="Sandbox",
    last_name="Agent",
    address_line1="101 Market St",
    city="San Francisco",
    state="CA",
    postal_code="94105",
    country="US",
    phone_number="4155552671",
)
EXAMPLE_MAX = 2500
ORDER_ID = re.compile("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def verify(condition):
    if not condition:
        raise DomainError("SITE_UNVERIFIED", 502)


def money(value):
    verify(type(value) is int and 0 <= value <= 1_000_000)
    return value


def test_quote(item, units, filters):
    """Persist only identity and selected options, never a provider URL or page text."""
    verify(type(units) is int and 1 <= units <= 20)
    options = {name: filters[name] for name in ("color", "size") if filters.get(name)}
    return {
        **item.facts(),
        "units": units,
        "options": options,
        "title": SITES[item.site][0] + " · " + item.code,
        "seller": "Zinc Sandbox",
        "total_minor": EXAMPLE_MAX,
        "currency": "USD",
    }


def specification(offer):
    item = Listing.from_offer(offer)
    verify(test_quote(item, offer["units"], offer["options"]) == offer)
    variant = [
        {"label": k.title(), "value": offer["options"][k]}
        for k in ("color", "size")
        if k in offer["options"]
    ]
    return {
        "url": item.url,
        "quantity": offer["units"],
        **({"variant": variant} if variant else {}),
    }


def read_identity(data, row):
    expected = specification(row["selected"])
    verify(
        ORDER_ID.fullmatch(data["id"])
        and data["metadata"] == {"alice_test": row["reference"]}
        and data["id"] == row.get("zinc_id", data["id"])
        and money(data["max_price"]) == money(row["approved"]) == EXAMPLE_MAX
        and data.get("retailer_credentials_id") is None
        and data.get("retailer_credentials_uuid") is None
        and not data.get("customer_notifications")
        and data.get("connect") is None
    )
    incoming = data["shipping_address"]
    for k, v in EXAMPLE_SHIPPING.items():
        verify(incoming[k] == v or (k == "phone_number" and incoming[k] == "+1" + v))
    verify(not incoming.get("address_line2"))
    (line,) = data["items"]
    verify(
        ORDER_ID.fullmatch(line["id"])
        and line["url"] == expected["url"]
        and type(line["quantity"]) is int
        and line["quantity"] == expected["quantity"]
        and (line.get("variant") or []) == expected.get("variant", [])
    )
    payment = data["payment"]
    verify(
        payment["simulated"] is True
        and payment["mode"] == "card"
        and not payment.get("payment_intent_id")
        and not payment.get("payment_method")
    )
    surcharge = money(payment["fee_cents"]) + money(payment["stripe_fee_cents"])
    verify(money(payment["authorized_cents"]) == row["approved"] + surcharge)
    return line, payment, surcharge


def receipt(data, row):
    line, payment, surcharge = read_identity(data, row)
    state = data["status"]
    if state in ("pending", "in_progress"):
        raise DomainError("SITE_PROCESSING", 409)
    if state in ("order_failed", "cancelled", "cancelled_by_retailer"):
        verify(not data.get("merchant_order_ids") and not payment.get("captured_cents"))
        return dict(number=data["id"], paid=False, phase="failed", state=state)
    result = data["job_result"]
    verify(
        state == "order_placed"
        and result["success"] is True
        and not result.get("error")
        and line["status"] in {"ordered", "shipped", "delivered"}
        and not line.get("cancellation_reason")
        and not line.get("error_type")
        and not data.get("returns")
        and not data.get("cancellation")
    )
    (simulated,) = data["merchant_order_ids"]
    (nested,) = result["merchant_order_ids"]
    verify(
        isinstance(simulated, str)
        and 0 < len(simulated) < 128
        and nested["merchant_order_id"] == simulated
    )
    price = result["price_components"]
    verify(price["currency"] == price["payment_currency"] == "USD")
    total = money(price["total"])
    verify(
        0 < total <= row["approved"]
        and money(price["converted_payment_total"]) == total
        and money(price["subtotal"])
        + money(price["shipping"])
        + money(price["tax"])
        + money(price["fees"])
        - money(price["discount"])
        == total
    )
    paid = payment["state"] == "captured"
    if paid:
        verify(money(payment["captured_cents"]) == total + surcharge)
    else:
        verify(payment["state"] == "authorized" and payment.get("captured_cents") is None)
    if line["status"] in {"shipped", "delivered"}:
        ids = line["tracking_number_ids"]
        tracks = data["tracking_numbers"]
        verify(
            ids
            and len(set(ids)) == len(ids) == len(tracks)
            and set(ids) == {track["id"] for track in tracks}
            and all(track["order_item_ids"] == [line["id"]] for track in tracks)
            and (line["status"] != "delivered" or all(t["status"] == "delivered" for t in tracks))
        )
    return dict(
        number=data["id"],
        paid=paid,
        phase=line["status"],
        state=state,
        total_minor=total,
        held_minor=payment["authorized_cents"],
        captured_minor=payment.get("captured_cents"),
        fee_minor=surcharge,
        merchant_ref=hashlib.sha256(simulated.encode()).hexdigest(),
    )


def compatible(old, new):
    """An original order can progress without changing the approved item or the provider order."""
    if not old:
        return True
    if old == new:
        return True
    stages = {"ordered": 0, "shipped": 1, "delivered": 2}
    frozen = ("number", "merchant_ref", "total_minor", "held_minor", "fee_minor")
    return (
        old.get("phase") in stages
        and new.get("phase") in stages
        and stages[old["phase"]] <= stages[new["phase"]]
        and (not old["paid"] or new["paid"])
        and all(old[k] == new[k] for k in frozen)
    )


class ZincTest:
    def __init__(self):
        self.path = os.getenv("DESK_ZINC_TEST_FILE")
        self.transport = None

    def _credential(self):
        p = Path(self.path or ".")
        if not (
            p.is_absolute()
            and p.resolve() == p
            and p.is_file()
            and p.stat().st_uid == os.geteuid()
            and not p.stat().st_mode & 0o077
            and p.stat().st_size <= 512
        ):
            raise DomainError("SITE_DEMO_DISABLED", 409)
        key = p.read_text().strip()
        if not re.fullmatch(r"zn_test_[a-zA-Z0-9_-]{16,480}", key):
            raise DomainError("SITE_DEMO_DISABLED", 409)
        return key

    def binding(self):
        return hashlib.sha256((BASE + self._credential()).encode()).hexdigest()

    def available(self):
        try:
            self.binding()
            return True
        except (DomainError, OSError, ValueError):
            return False

    def _call(self, binding, endpoint, *, body=None, params=None):
        key = self._credential()
        verify(hashlib.sha256((BASE + key).encode()).hexdigest() == binding)
        headers = {"Authorization": "Bearer " + key}
        if body is not None:
            verify(endpoint == "/orders")
            headers["Idempotency-Key"] = body["idempotency_key"]
        try:
            with httpx.Client(
                transport=self.transport,
                follow_redirects=False,
                trust_env=False,
                timeout=httpx.Timeout(10, connect=4),
            ) as client:
                response = bounded_json_request(
                    client,
                    "POST" if body else "GET",
                    BASE + endpoint,
                    headers=headers,
                    json_body=body,
                    params=params,
                    max_bytes=500_000,
                    deadline=monotonic() + 14,
                )
        except httpx.HTTPStatusError as error:
            if error.response.status_code in (401, 403):
                raise DomainError("SITE_DEMO_DISABLED", 409) from None
            if error.response.status_code == 429:
                raise DomainError("SITE_BUSY", 503) from None
            raise DomainError("SITE_UNVERIFIED", 502) from None
        verify(isinstance(response, dict))
        return response

    def recheck(self, query, offer, binding):
        verify(
            query.quantity == offer["units"] and specification(offer)["quantity"] == query.quantity
        )
        state = self._call(binding, "/sandbox/status")
        if state.get("claimed") is not False:
            raise DomainError("SITE_DEMO_DISABLED", 409)
        return offer

    def submit(self, row, guard):
        ref = row["reference"]
        order = dict(
            products=[specification(row["selected"])],
            max_price=EXAMPLE_MAX,
            shipping_address=EXAMPLE_SHIPPING,
            metadata={"alice_test": ref},
            idempotency_key=str(UUID(hex=ref)),
            payment={"mode": "card"},
        )
        guard()
        result = self._call(row["binding"], "/orders", body=order)
        read_identity(result, row)
        return result["id"]

    def receipt(self, row):
        # Never re-send a POST after a timeout. Find exactly one matching
        # metadata reference and read its order independently.
        match = self._call(
            row["binding"],
            "/orders",
            params={"metadata_key": "alice_test", "metadata_value": row["reference"], "limit": 2},
        )
        verify(match["total"] == 1)
        (order,) = match["orders"]
        ident = order["id"]
        verify(
            ORDER_ID.fullmatch(ident)
            and ident == row.get("zinc_id", ident)
            and order["metadata"] == {"alice_test": row["reference"]}
        )
        original = self._call(row["binding"], "/orders/" + ident)
        verify(original.get("id") == ident)
        proof = receipt(original, row)
        verify(compatible(row.get("receipt"), proof))
        return proof
