"""The owner, in the provider's isolated card and the local review, controls this checkout."""

from collections import OrderedDict
from dataclasses import dataclass
import os
import secrets
from threading import RLock
from time import monotonic

from cryptography.fernet import InvalidToken
from fastapi.responses import HTMLResponse
from pydantic import Field
import httpx

from ..calendar import iso
from ..store import DomainError
from . import owner_checkout as ledger, zinc_guest as provider
from .owner_checkout import Version, require

FAULTS = (
    httpx.HTTPError,
    TimeoutError,
    ValueError,
    TypeError,
    KeyError,
    AttributeError,
    IndexError,
    OverflowError,
    RecursionError,
    OSError,
    InvalidToken,
)


class GuestConsent(Version):
    review: str = Field(pattern=r"^[0-9a-f]{32}$")
    confirmation: str = Field(min_length=8, max_length=8192, strict=True)
    total: int = Field(gt=0, strict=True)
    hold: int = Field(gt=0, strict=True)
    accepts_us_only: bool = Field(strict=True)


@dataclass(frozen=True)
class Review:
    id: str
    login: str
    version: int
    deadline: float
    estimate: dict
    app: dict


class GuestCheckout:
    def __init__(self, service):
        self.service = service
        self.vault = service.runtime.access.vault
        self.enabled = os.getenv("DESK_ZINC_GUEST_CHECKOUT") == "1"
        self.api = provider.ZincClient()
        self.lock = RLock()
        self.pending = OrderedDict()
        self.template = None

    def _prune(self):
        for key, value in list(self.pending.items()):
            if value.deadline <= monotonic():
                del self.pending[key]

    def _ready(self, principal, ident, change):
        row = ledger.read(self.service, principal, ident, change)
        require(
            self.enabled
            and ledger.has_guest_terms(row)
            and not row.get("local_recovered")
            and row["state"] == "chosen"
            and row["expires"] > iso(self.service.store.clock()),
            "MARKET_REVIEW_EXPIRED",
        )
        return row

    def review(self, principal, ident, change):
        row = self._ready(principal, ident, change)

        def check():
            self._ready(principal, ident, change)

        try:
            markup = self.api.template()
            check()
            started = monotonic()
            estimate, app = provider.quote(self.api, row, check)
            check()
        except FAULTS:
            raise DomainError("MARKET_GUEST_UNAVAILABLE", 503) from None
        with self.lock:
            self._prune()
            self.template = markup
            key = secrets.token_hex(16)
            self.pending[ident] = Review(
                key, row["editor"], row["version"], started + 540, estimate, app
            )
            self.pending.move_to_end(ident)
            while len(self.pending) > 32:
                self.pending.popitem(last=False)
        return {"review": key, "estimate": estimate, "app": app}

    def frame(self, principal):
        # This document gets no account, money or order data. The parent sends
        # the one short-lived tool result after the isolated UI handshake.
        self.service.owner(principal)
        require(self.enabled and self.template, "MARKET_REVIEW_EXPIRED")
        return HTMLResponse(
            self.template,
            headers={
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": (
                    "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' https://mcp.zinc.com/mcp/_mcp-use/views/order-confirm/assets/; "
                    "style-src 'unsafe-inline' https://mcp.zinc.com/mcp/_mcp-use/views/order-confirm/assets/; "
                    "img-src data: https://mcp.zinc.com/mcp/img/; connect-src 'none'; base-uri 'none'; "
                    "form-action 'none'; frame-ancestors 'self'"
                ),
                "Permissions-Policy": "microphone=(), camera=(), geolocation=(), payment=()",
            },
        )

    def approve(self, principal, ident, change):
        row = self._ready(principal, ident, change)
        with self.lock:
            self._prune()
            review = self.pending.get(ident)
            require(
                review
                and change.review == review.id
                and review.version == row["version"]
                and review.login == row["editor"],
                "MARKET_REVIEW_EXPIRED",
            )
            args = review.app["result"]["_meta"]
            require(
                secrets.compare_digest(change.confirmation.encode(), args["confirmation"].encode())
                and change.total == review.estimate["total"]
                and change.hold == review.estimate["hold"]
                and change.accepts_us_only is True
            )
            del self.pending[ident]
        # Claim before network I/O. No blind replay after a lost reply, even after restart.
        row.update(state="requesting", estimate=review.estimate)
        ledger.save(self.service, principal, row)

        def guard():
            fresh = ledger.read(
                self.service,
                principal,
                ident,
                Version(
                    item=change.item,
                    units=change.units,
                    version=row["version"],
                    task_id=change.task_id,
                ),
            )
            require(
                fresh["state"] == "requesting"
                and review.deadline > monotonic()
                and fresh["expires"] > iso(self.service.store.clock())
            )

        try:
            data = self.api.tool("place-order", args, guard)["structuredContent"]
            provider.verify(
                data["max_price_cents"] == review.estimate["cap"]
                and data.get("status") == "requires_action"
                and data.get("order_id") is None
            )
            pid, status, url, order = provider.payment(data["payment"], review.estimate)
            provider.verify(status == "payment_due" and not order)
        except (DomainError, *FAULTS):
            # It may already exist. Do not regenerate checkout or infer a payment.
            row.update(state="provider_check")
            return {"record": ledger.save(self.service, principal, row)}
        row.update(state=status, payment=self.vault.encrypt(pid))
        return {"record": ledger.save(self.service, principal, row), "payment_url": url}

    def check(self, principal, ident, change):
        row = ledger.read(self.service, principal, ident, change)
        require(
            self.enabled and row["state"] in ledger.HOSTED and row.get("payment"),
            "MARKET_NO_PAYMENT_REFERENCE",
        )

        def guard():
            ledger.read(self.service, principal, ident, change)

        try:
            pid = self.vault.decrypt(row["payment"])
            data = self.api.tool("get-payment-status", {"payment_id": pid}, guard)[
                "structuredContent"
            ]
            _, state, url, order = provider.payment(data, row["estimate"], expected_id=pid)
            if row.get("order_ref"):
                provider.verify(order and self.vault.decrypt(row["order_ref"]) == order)
            if order:
                proof = self.api.tool("get-order", {"order_id": order}, guard)["structuredContent"]
                state, result = provider.check_order(proof, order, row)
                row["order_ref"] = self.vault.encrypt(order)
                if result:
                    previous = row.get("provider_result")
                    phases = ("ordered", "shipped", "delivered")
                    provider.verify(
                        not previous
                        or (
                            result["total"] == previous["total"]
                            and phases.index(result["phase"]) >= phases.index(previous["phase"])
                        )
                    )
                    row["provider_result"] = result
            if row.get("provider_result"):
                provider.verify(state == "placed")
            provider.verify(row["state"] != "provider_failed" or state == "provider_failed")
        except FAULTS:
            raise DomainError("MARKET_GUEST_UNAVAILABLE", 503) from None
        row["state"] = state
        # A first-party checkout URL is never kept in a ledger, conversation or error.
        return {
            "record": ledger.save(self.service, principal, row),
            **(
                {"payment_url": url}
                if url and state == "payment_due" and not row.get("local_recovered")
                else {}
            ),
        }
