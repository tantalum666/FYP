"""Bind a reviewed Shopify subtotal to a single hosted dev-store checkout."""

import os
from uuid import uuid4

from pydantic import Field

from .commerce_review import ChatReviews
from .shop_guest_checkout import CheckoutChoice
from .shopify_development import DevStore, profile, configuration_error, unverified
from .store import DomainError


class TestCheckoutChoice(CheckoutChoice):
    checked_at: str = Field(min_length=1, max_length=48)
    confirm_test_draft: bool = Field(strict=True)


class ShopifyTestOrders(ChatReviews):
    def __init__(self, runtime):
        super().__init__(runtime, "SHOPIFY")
        self.provider = DevStore(profile(os.getenv("DESK_SHOPIFY_DEV_PROFILE")))

    @property
    def enabled(self):
        return self.provider.account is not None

    def start(self, principal, chat, token, number, choice, guard):
        if not self.enabled:
            raise configuration_error()
        if not choice.confirm_test_draft or choice.unit_minor <= 0:
            raise DomainError("SHOPIFY_TEST_REVIEW_REQUIRED", 409)
        # A newly generated tag wins only on INSERT. A concurrent click or an
        # interrupted POST finds the winner and can only read its original draft.
        with self.lock:
            shop_id = self.provider.check()
            guard()
            tag = "AJ-" + uuid4().hex
            row = self.insert(
                dict(shop_id=shop_id, tag=tag, currency=choice.currency, unit_minor=choice.unit_minor,
                     quantity=choice.quantity, approved=choice.quantity * choice.unit_minor,
                     submitted_at=int(self.store.clock().timestamp())),
                f"shopify-dev/{token}/{number}/{choice.quantity}", principal, chat, state="checking",
            )
            if (row["shop_id"], row["currency"], row["unit_minor"]) != (
                shop_id, choice.currency, choice.unit_minor
            ):
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            # Bind before the first external write. A timeout must leave a
            # read-only way back to this exact tag and approved quantity.
            guard(reserved=row["id"])
            if row["tag"] == tag:
                row["draft_id"] = self.provider.create(row, guard)
                self._save(row)
            return self.refresh(row, guard)

    def refresh(self, row, guard):
        draft_id, outcome = self.provider.read(row)
        guard()
        if row.get("draft_id") != draft_id or row.get("receipt") != outcome.get("receipt"):
            row["draft_id"] = draft_id
            if outcome["state"] == "completed":
                row.update(state="completed", receipt=outcome["receipt"])
            self._save(row)
        return {
            "id": row["id"], "state": outcome["state"], "currency": row["currency"],
            "total_minor": row["approved"], "quantity": row["quantity"],
            **({"checkout_url": outcome["url"]} if "url" in outcome else {}),
            **({"order": row["receipt"]["order"]} if row.get("receipt") else {}),
        }

    def read(self, principal, chat, ident, guard):
        with self.lock:
            row = self._get(ident, self.owner(principal), chat.id)
            if row["task_id"] != chat.task_id or self.provider.check() != row["shop_id"]:
                raise unverified()
            return self.refresh(row, guard)

    def verify_original(self, row):
        if self.provider.check() != row["shop_id"]:
            raise unverified()
        draft_id, outcome = self.provider.read(row)
        row["draft_id"] = draft_id
        if outcome["state"] == "completed":
            row.update(state="completed", receipt=outcome["receipt"])
        # Keep the invoice link out of the persisted order and the chat log.
        return outcome.get("url")
