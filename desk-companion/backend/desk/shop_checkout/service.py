"""Confirm exact Woo cart terms; recover payments from the shop and its Stripe sandbox."""

from datetime import timedelta
import os

from ..calendar import iso
from ..commerce_review import ChatReviews
from ..store import DomainError
from . import cart_changes
from .provider import WooSandbox
from .terms import CheckoutItemsChanged, ShopBrowse, ShopQuery


REFUND_STATES = {"refunded", "partially_refunded", "refund_pending", "refund_review"}
RECEIPT_STATES = REFUND_STATES | {"completed", "refund_retry", "unverified"}
UNAVAILABLE_CHOICES = {
    "SHOP_ITEM_UNAVAILABLE", "SHOP_AMBIGUOUS", "SHOP_DELIVERY_UNAVAILABLE",
    "SHOP_OVER_BUDGET", "SHOP_NO_MATCH", "SHOP_BROWSE_REFINE",
}


def public_quote(quote):
    result = {k: v for k, v in quote.items() if k not in {"checkout_basis", "limits"}}
    terms = quote["terms"]
    if len(terms.get("items", [])) == 1:
        # Keep the original single-product display fields for earlier clients.
        line = terms["items"][0]
        result.update(
            name=quote["item_names"][str(line["product_id"])],
            unit_minor=line["subtotal_minor"] // line["quantity"],
            terms={**terms, **{k: line[k] for k in ("product_id", "sku", "quantity")}},
        )
    return result


def public_option(option, number, *, catalogue, edited):
    quote = option["quote"]
    terms = quote["terms"]
    result = {
        "number": option.get("number", number),
        **{field: option[field] for field in ("name", "sku", "quantity")},
        **{field: terms[field] for field in ("shipping_minor", "total_minor")},
    }
    if catalogue:
        result.update(subtotal_minor=terms["subtotal_minor"], requires_delivery=bool(terms.get("rate_id")))
    if edited and len(terms.get("items", [])) > 1:
        result["basket_items"] = [
            {"name": quote["item_names"][str(line["product_id"])], "sku": line["sku"], "quantity": line["quantity"]}
            for line in terms["items"]
        ]
    elif option.get("basket_items"):
        result["basket_items"] = option["basket_items"]
    return result


def public(row):
    quote = row.get("quote")
    receipt = row.get("receipt") if row["state"] in RECEIPT_STATES else None
    if receipt and (row.get("receipt_stale") or row["state"] == "unverified"):
        receipt = {**receipt, "last_verified": True, "can_cancel": False}
    options = {}
    if row["state"] == "choosing":
        catalogue = row.get("catalogue") is not None
        if catalogue:
            options["catalogue"] = row["catalogue"]
            if "comparison" in row:
                options["comparison"] = row["comparison"]
        options["alternatives"] = [
            public_option(option, number, catalogue=catalogue, edited=bool(row.get("active_edit")))
            for number, option in enumerate(row["alternatives"], 1)
        ]
    draft = {}
    if row["state"] in {"edit_unavailable", "revising"}:
        items, names, budget = cart_changes.current_basket(row)
        draft["edit_lines"] = [
            {"product": item["product"], "name": names.get(item["product"], item["product"]),
             "quantity": item.get("quantity", 1)}
            for item in items
        ]
    else:
        limits = (quote or {}).get("limits") or {}
        budget = limits.get("budget_minor", (row.get("request") or {}).get("budget_minor"))
    if budget is not None:
        draft["budget_minor"] = budget
    if row.get("catalogue_items") and row["state"] in {"quoted", "reprice", "edit_unavailable", "revising", "expired"}:
        draft["catalogue_items"] = row["catalogue_items"]
    return {
        "id": row["id"],
        **({"can_watch":True} if row.get("merchant_enrolment") and quote and row.get("approved") is None
           and row["state"] in {"quoted","reprice","expired"} else {}),
        "version": row["version"],
        "state": row["state"],
        **({"cart_adjusted": True} if row.get("active_edit") else {}),
        **({"previous_purchase_minor": row["previous_purchase_minor"]} if "previous_purchase_minor" in row else {}),
        **({"quiet_update": True} if row.get("quiet_update") else {}),
        "quote": public_quote(quote) if quote else None,
        "review_minor": quote["terms"]["total_minor"] if quote else None,
        "previous": public_quote(row["previous"]) if row.get("previous") else None,
        "approved_minor": row.get("approved"),
        "receipt": receipt,
        "cancel_unavailable": row.get("cancel_unavailable", False),
        **({"checkout_change": row["checkout_change"]} if "checkout_change" in row else {}),
        **({"unavailable_product": row["unavailable_product"]} if not quote and "unavailable_product" in row else {}),
        **({"unavailable_reason": row["unavailable_reason"]} if row.get("unavailable_reason") else {}),
        **({"can_search_again": True} if row["state"] == "unavailable" and
           (row.get("request") or row.get("catalogue") is not None) else {}),
        **({"needs_edit_details": True} if row.get("edit_needs_clarification") else {}),
        **options,
        **draft,
    }


class ShopOrders(ChatReviews):
    follow_states = ("submitting", "checking", "refund_pending")

    @staticmethod
    def review_view(db, row):
        return public(row)

    def __init__(self, runtime):
        super().__init__(runtime, "SHOP")
        config = os.getenv("DESK_WOO_SANDBOX_CONFIG")
        self.classroom = os.getenv("DESK_CLASSROOM_COMMERCE") == "1"
        self.provider = WooSandbox(config, classroom=self.classroom)
        new_store = os.getenv("DESK_CLASSROOM_MERCHANT_CONFIG")
        self.classroom_provider = (self.provider if self.classroom else
                                   WooSandbox(new_store, classroom=True) if new_store else None)
        self.enabled = bool(config or new_store)
        # The legacy merchant can still settle old receipts and enrolled flight
        # payments. Never switch a Shopify purchase to it on an enrolment error.
        # Catalog search needs no dev store. A flight settlement account alone
        # must never enrol this desk in the earlier test shop.
        self.shopify_only = not config or bool(os.getenv("DESK_SHOPIFY_DEV_PROFILE"))

    @property
    def accepts_new_baskets(self):
        return self.enabled and not self.shopify_only

    def _provider_for(self, row):
        if "merchant_enrolment" not in row:
            return self.provider
        provider = self.classroom_provider
        if not provider or not row.get("merchant_enrolment"):
            raise DomainError("SHOP_TEST_CONFIG", 409)
        return provider.pinned(row["merchant_enrolment"])

    def has_open_choices(self, principal, chat):
        if not self.enabled:
            return False
        owner = self.owner(principal)
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            return db.execute(
                """SELECT 1 FROM sandbox_shop_orders WHERE owner=? AND chat=?
                   AND json_extract(data,'$.task_id') IS ? AND json_extract(data,'$.state')='choosing'
                   AND json_extract(data,'$.expires')>? LIMIT 1""",
                (owner, chat.id, chat.task_id, iso(self.store.clock())),
            ).fetchone() is not None

    def prepare(self, query, *, original=None):
        if not self.enabled or (original is None and self.shopify_only):
            raise DomainError("SHOP_DISABLED", 403)
        with self.store.connection() as db:
            if self.store.settings(db)["hide_private"]:
                raise DomainError("PRIVATE_CONTEXT_HIDDEN", 403)
        if original is None:
            provider = self.classroom_provider or self.provider
            binding = {"merchant_enrolment": provider.enrolment()} if self.classroom_provider else {}
            if binding:
                provider = provider.pinned(binding["merchant_enrolment"])
        else:
            provider = self._provider_for(original)
            binding = {k: original[k] for k in ("merchant_enrolment",) if k in original}
        quote = provider.browse(query) if isinstance(query, ShopBrowse) else provider.quote(query)
        return {
            "shop_quote": {**({"request": query.model_dump(exclude_defaults=True)} if isinstance(query, ShopQuery) else {}), **quote, **binding},
            "saved": False,
        }

    def revise(self, change, key, principal, chat, words, reference=None):
        return public(cart_changes.revise(self, change, principal, chat, key, words, reference))

    def attach(self, quote, key, principal, chat, *, previous_purchase_minor=None, validate_source=None, price_watch_origin=None):
        row = {
            "request": quote.get("request"),
            "expires": iso(self.store.clock() + timedelta(minutes=15)),
            "next_read": 0,
            **({ "merchant_enrolment": quote["merchant_enrolment"] } if "merchant_enrolment" in quote else {}),
        }
        if previous_purchase_minor is not None:
            row["previous_purchase_minor"] = previous_purchase_minor
        if price_watch_origin:
            row["price_watch_origin"]=price_watch_origin
        if "alternatives" in quote:
            row.update(unavailable_product=quote["unavailable_product"], alternatives=quote["alternatives"])
            if "catalogue" in quote:
                row["catalogue"] = quote["catalogue"]
                if "comparison" in quote:
                    row["comparison"] = quote["comparison"]
            return public(self.insert(row, key, principal, chat, state="choosing", validate_source=validate_source))
        row["quote"] = {k: v for k, v in quote.items() if k not in {"checkout_basis", "request", "merchant_enrolment"}}
        return public(self.insert(row, key, principal, chat, validate_source=validate_source))

    def refine(self, selected, key, principal, chat):
        owner = self.owner(principal)
        if not chat or chat.owner != owner:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        ref = selected.review
        with self.lock:
            row = self._get(ref.id, owner, chat.id)
            if row.get("task_id") != chat.task_id:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
            marker = {"key": key, "filter": selected.model_dump()}
            if row.get("last_filter") == marker:
                return public(row)
            if (ref.amount_minor is not None or row["version"] != ref.version or
                row["state"] not in {"choosing", "expired"} or row.get("catalogue") is None or row.get("quote")):
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            try:
                result = self.prepare(selected.query, original=row)["shop_quote"]
                alternatives = result["alternatives"]
                row["comparison"] = result.get("comparison")
                row.pop("unavailable_reason", None)
            except DomainError as error:
                if error.code not in UNAVAILABLE_CHOICES | {"SHOP_PROVIDER_UNAVAILABLE"}:
                    raise
                row["unavailable_reason"] = error.code
                row.pop("comparison", None)
                alternatives = []
            row.update(catalogue=selected.query.model_dump(exclude_none=True), alternatives=alternatives,
                       unavailable_product=selected.query.search, state="choosing", last_filter=marker,
                       expires=iso(self.store.clock()+timedelta(minutes=15)), version=row["version"]+1)
            row.pop("last_choice", None)
            with self.store.connection(write=True) as db:
                self.runtime.personal_context.require_owner_transaction(db, principal)
                self._write_row(db, row)
            return public(row)

    def search_again(self, ref, principal, chat):
        with self.lock:
            row = self._get(ref.id, self.owner(principal), chat)
            if row["state"] != "unavailable" or ref.version != row["version"]:
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            if row.get("catalogue") is not None:
                return self.prepare(ShopBrowse.model_validate(row["catalogue"]), original=row)
            if not row.get("request"):
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            return self.prepare(ShopQuery.model_validate(row["request"]), original=row)

    def choose(self, ref, index, principal, chat):
        """Select one offered cart for a fresh quote, or dismiss the offer set."""
        with self.lock:
            row = self._get(ref.id, self.owner(principal), chat)
            choice = {**ref.model_dump(), "index": index}
            if row.get("last_choice") == choice:
                return public(row)
            if row["state"] != "choosing" or row["version"] != ref.version or ref.amount_minor is not None:
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            now = self.store.clock()
            if row["expires"] <= iso(now):
                self._state(row, "expired")
            elif index is None:
                self._state(row, "cancelled")
            else:
                if not 0 <= index < len(row["alternatives"]):
                    raise DomainError("SHOP_CHOICE_AMBIGUOUS", 409)
                try:
                    quote = self._provider_for(row).requote(row["alternatives"][index])
                except DomainError as error:
                    if error.code not in UNAVAILABLE_CHOICES:
                        raise
                    row["unavailable_reason"] = error.code
                    row["alternatives"] = self._remaining_options(row, index)
                    if row["alternatives"]:
                        row["version"] += 1
                    else:
                        self._state(row, "unavailable")
                else:
                    if row.get("catalogue") is not None:
                        row["catalogue_items"] = [
                            {"sku": choice["sku"], "name": choice["name"]} for choice in row["alternatives"]
                        ]
                    row.update(quote=quote, expires=iso(now + timedelta(minutes=15)))
                    row.pop("unavailable_reason", None)
                    del row["alternatives"]
                    self._state(row, "quoted")
            row["last_choice"] = choice
            self._save(row)
            return public(row)

    def _remaining_options(self, row, failed):
        remaining = []
        for index, option in enumerate(row["alternatives"]):
            if index == failed:
                continue
            try:
                quote = self._provider_for(row).requote(option)
            except DomainError as error:
                if error.code in UNAVAILABLE_CHOICES:
                    continue
                raise
            line = next(line for line in quote["terms"]["items"] if line["sku"] == option["sku"])
            remaining.append({
                **option, "quote": quote, "name": quote["item_names"][str(line["product_id"])],
                "number": option.get("number", index + 1),
            })
        return remaining

    def _check(self, row):
        self._state(row, "checking")
        row["next_read"] = self.store.clock().timestamp() + 8
        self._save(row)
        try:
            receipt = self._provider_for(row).receipt(row["id"], row["quote"])
            if receipt:
                self._apply_receipt(row, receipt)
            elif self.store.clock().timestamp() - row["submitted_at"] > 60:
                self._state(row, "retry")
        except DomainError as error:
            if error.code in {"SHOP_UNVERIFIED", "SHOP_TEST_CONFIG"}:
                self._state(row, "unverified")
            elif error.code == "SHOP_PAYMENT_FAILED":
                self._state(row, "failed")
        self._save(row)

    def read(self, ident, owner, chat, *, following=False):
        with self.lock:
            row = self._read_row(ident, owner, chat, following)
            if row is None:
                return None
            now = self.store.clock()
            if row["state"] in {"choosing", "quoted", "reprice"} and row["expires"] <= iso(now):
                self._state(row, "expired")
                self._save(row)
            elif row["state"] in {"submitting", "checking"} and row["next_read"] <= now.timestamp():
                self._check(row)
            elif row["state"] == "refund_pending" and row["next_read"] <= now.timestamp():
                self._read_payment(row)
            return public(row)

    def _apply_receipt(self, row, receipt):
        prior = row.get("receipt")
        if not receipt or (
            prior
            and any(receipt.get(k) != prior.get(k) for k in ("order", "charged_minor", "test_mode"))
        ) or (
            row.get("payment_fingerprint")
            and row["payment_fingerprint"] != receipt.get("payment_fingerprint")
        ):
            self._state(row, "unverified")
            return
        refund = receipt.get("refund_status")
        if prior and (
            (prior.get("refunded_minor") or 0) > (receipt.get("refunded_minor") or 0)
            or (prior.get("buyer_cancel_requested") and not receipt.get("buyer_cancel_requested"))
            or (prior.get("refund_status") in {"pending", "partial", "succeeded"} and not refund)
            or (prior.get("pending_minor") and receipt.get("pending_minor") is None)
        ):
            row["receipt_stale"] = True
            if refund != "pending" or receipt.get("refunded_minor") is not None:
                self._state(row, "refund_review")
                return
        else:
            if fingerprint := receipt.get("payment_fingerprint"):
                # A rejected read must not change the binding of a historical receipt.
                row["payment_fingerprint"] = fingerprint
            row.pop("receipt_stale", None)
            row["receipt"] = {k: v for k, v in receipt.items() if k != "payment_fingerprint"}
        if refund == "succeeded":
            self._state(row, "refunded")
        elif refund == "partial":
            self._state(row, "partially_refunded")
        elif refund == "needs_review":
            self._state(row, "refund_review")
        elif refund == "pending" or receipt.get("buyer_cancel_requested"):
            now = self.store.clock().timestamp()
            overdue = now - row.get("cancel_requested_at", now) > 120
            self._state(row, "refund_review" if overdue else "refund_pending")
        elif row.get("cancel_requested_at"):
            if receipt.get("can_cancel") and not row.get("cancel_unavailable"):
                self._state(row, "refund_retry")
            else:
                row["cancel_unavailable"] = True
                self._state(row, "completed")
        else:
            self._state(row, "completed")

    def _read_payment(self, row, required=False):
        row["next_read"] = self.store.clock().timestamp() + 8
        try:
            self._apply_receipt(row, self._provider_for(row).receipt(row["id"], row["quote"]))
        except DomainError as error:
            if error.code in {"SHOP_UNVERIFIED", "SHOP_PAYMENT_FAILED", "SHOP_TEST_CONFIG"}:
                self._state(row, "unverified")
            elif row.get("receipt"):
                row["receipt_stale"] = True
            elif required:
                raise
        self._save(row)

    def cancel(self, ref, principal, chat):
        owner = self.owner(principal)
        with self.lock:
            row = self._get(ref.id, owner, chat)
            if row["state"] in REFUND_STATES:
                self._read_payment(row, required=True)
                return public(row)
            if (
                row["state"] not in {"completed", "refund_retry"}
                or ref.version != row["version"]
                or ref.amount_minor != public(row)["review_minor"]
            ):
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            self._read_payment(row, required=True)
            if row["state"] not in {"completed", "refund_retry"} or row.get("receipt_stale"):
                return public(row)
            if not row["receipt"].get("can_cancel"):
                row["cancel_unavailable"] = True
                self._save(row)
                return public(row)
            row.update(cancel_requested_at=self.store.clock().timestamp(), next_read=0)
            self._state(row, "refund_pending")
            self._save(row)
            try:
                self._provider_for(row).cancel(ref.id, row["receipt"])
            except DomainError as error:
                if error.code == "SHOP_CANCEL_UNAVAILABLE":
                    row["cancel_unavailable"] = True
            self._read_payment(row)
            return public(row)

    def reopen(self, ident, principal, chat):
        owner = self.owner(principal)
        with self.lock:
            row = self._get(ident, owner, chat)
            if row["state"] not in RECEIPT_STATES:
                return self.read(ident, owner, chat)
            self._read_payment(row, required=True)
            return public(row)

    def decide(self, review, principal, chat):
        owner = self.owner(principal)
        if not self.enabled:
            raise DomainError("SHOP_DISABLED", 403)
        with self.lock:
            row = self._get(review.id, owner, chat)
            if row.get("last_review") == review.model_dump():
                return public(row)
            if (
                row["state"] not in {"quoted", "reprice", "retry"}
                or review.version != row["version"]
                or review.amount_minor != row["quote"]["terms"]["total_minor"]
            ):
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            if row["state"] != "retry" and row["expires"] <= iso(self.store.clock()):
                self._state(row, "expired")
                self._save(row)
                raise DomainError("SHOP_REVIEW_CHANGED", 409)
            if review.action == "decline":
                if row["state"] == "retry":
                    raise DomainError("SHOP_UNVERIFIED", 409)
                row["last_review"] = review.model_dump()
                self._state(row, "cancelled")
                self._save(row)
                return public(row)
            now = self.store.clock()
            recovering = row["state"] == "retry"
            row.update(
                last_review=review.model_dump(),
                approved=review.amount_minor,
                submitted_at=now.timestamp(),
                next_read=now.timestamp() + 45,
            )
            self._state(row, "submitting")
            with self.store.connection(write=True) as db:
                self.runtime.personal_context.require_owner_transaction(db,principal)
                self.runtime.price_watches.claim_purchase(db,"shop",row)
                self._write_row(db,row)
            try:
                revised = self._provider_for(row).checkout(row["id"], row["quote"])
            except CheckoutItemsChanged as error:
                if recovering:
                    self._state(row, "unverified")
                else:
                    row["checkout_change"] = error.change
                    self._state(row, "items_changed")
                self._save(row)
                return public(row)
            except DomainError as error:
                if not recovering and error.code in {
                    "SHOP_ITEM_UNAVAILABLE", "SHOP_AMBIGUOUS", "SHOP_DELIVERY_UNAVAILABLE", "SHOP_OVER_BUDGET",
                    "SHOP_TEST_ENROLMENT_EXPIRED",
                }:
                    row["unavailable_reason"] = error.code
                    self._state(row, "unavailable")
                    self._save(row)
                elif error.code == "SHOP_UNVERIFIED":
                    self._state(row, "unverified")
                    self._save(row)
                else:
                    self._check(row)
                return public(row)
            if revised:
                row.update(
                    previous=row["quote"], quote=revised, expires=iso(now + timedelta(minutes=15))
                )
                self._state(row, "reprice")
                self._save(row)
            else:
                self._check(row)
            return public(row)
