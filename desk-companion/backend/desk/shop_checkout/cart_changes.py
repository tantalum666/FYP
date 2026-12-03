"""Change an unpaid, chat-bound basket. Every edited basket receives a new price review."""

from datetime import timedelta
import hashlib
import json
import re
import unicodedata
from typing import Literal

from pydantic import Field, model_validator

from .. import hkd
from ..calendar import iso
from ..commerce_quotes import QuoteRequestBase
from ..schemas import StrictModel
from ..store import DomainError, encode
from .catalog import normalized
from .terms import MAX_LINES, MAX_QUANTITY, ProductName, ShopQuery


class LineChange(StrictModel):
    action: Literal["add", "subtract", "set", "remove"]
    product: ProductName
    quantity: int | None = Field(default=None, ge=0, le=MAX_QUANTITY, strict=True)
    required_attributes: dict[ProductName, ProductName] = Field(default_factory=dict, max_length=8)

    @model_validator(mode="after")
    def units(self):
        if not self.product.strip() or any(
            not k.strip() or not v.strip() for k, v in self.required_attributes.items()
        ):
            raise ValueError("Identify the product and its requested attributes.")
        if self.action == "remove":
            if self.quantity not in (None, 0):
                raise ValueError("Use subtract to remove a particular number of units.")
        elif self.quantity is None or (self.quantity == 0 and self.action != "set"):
            raise ValueError("This change requires a selling-unit quantity.")
        if self.action != "add" and self.required_attributes:
            raise ValueError("Identify an existing line by its reviewed product or SKU.")
        return self


class BasketChange(QuoteRequestBase):
    changes: list[LineChange] = Field(default_factory=list, max_length=MAX_LINES)
    recheck: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def requested(self):
        if not self.changes and self.budget_minor is None and not self.recheck:
            raise ValueError("Specify the requested change, budget, or price recheck.")
        return self


EDIT_TOOL = {
    "name": "sandbox_shop_revise",
    "description": (
        "Amend the owner's existing unpaid WooCommerce TEST basket in this chat. Add units, subtract "
        "units, set the final number of selling units, or remove a whole product. Keep every other line "
        "and the original delivery and budget constraints. Only pass a new budget when the owner states "
        "one. Use recheck for a fresh price of the same basket. A reviewed purchase requires the owner's "
        "separate confirmation; this operation cannot place, pay, or refund an order."
    ),
    "parameters": BasketChange.model_json_schema(),
}

EDITABLE_SQL = """(json_extract(data,'$.state') IN ('quoted','reprice','revising','edit_unavailable')
                  OR (json_extract(data,'$.state')='expired' AND json_type(data,'$.quote')='object'))"""


def current_basket(row):
    if row["state"] in {"revising", "edit_unavailable"}:
        request = ShopQuery.model_validate(row["request"])
        return (
            [item.model_dump(exclude_defaults=True) for item in request.requested_items()],
            dict(row.get("edit_names") or {}),
            request.budget_minor,
        )
    quote = row["quote"]
    terms = quote["terms"]
    limits = quote.get("limits") or {}
    details = terms.get("items") or [terms]
    items, names = [], {}
    for line in details:
        ident, sku = str(line["product_id"]), line["sku"]
        names[sku] = (quote.get("item_names") or {}).get(ident) or quote.get("name") or sku
        items.append(
            {
                "product": sku,
                "quantity": line["quantity"],
                "required_attributes": (limits.get("attributes") or {}).get(ident, {}),
            }
        )
    cap = limits.get("budget_minor", (row.get("request") or {}).get("budget_minor"))
    return items, names, cap


def named_limit(words, wanted):
    text = hkd.present_text(unicodedata.normalize("NFKC", words)).casefold().replace(",", "")
    if re.search(
        r"预算不变|預算不變|不要(?:提高|增加)|do not (?:raise|increase)|keep (?:my |the )?(?:same |original )?(?:budget|cap|limit)",
        text,
    ):
        return False
    whole, cents = divmod(wanted, 100)
    number = str(whole) + (rf"\.{cents:02d}" if cents else r"(?:\.0{1,2})?")
    money = rf"(?:hk\$|hkd|港币|港幣|港元)?\s*{number}(?![\d.])"
    budget = r"(?:预算|預算|上限|限额|限額|最多|至多|不超过|不超過|budget|cap|limit|at most|up to)"
    return bool(
        re.search(budget + r"[^。！？!?.\d]{0,22}" + money, text)
        or re.search(
            money
            + r"\s*(?:港[元币幣])?\s*(?:做|为|是|作為|as)\s*(?:我的|新|the |my |new )*"
            + budget,
            text,
        )
    )


def changed_basket(row, change, words):
    items, names, prior_cap = current_basket(row)
    if change.currency not in (None, "HKD"):
        raise DomainError("SHOP_CURRENCY_UNAVAILABLE", 409)
    cap = prior_cap if change.budget_minor is None else change.budget_minor
    if prior_cap is not None and cap > prior_cap and not named_limit(words, cap):
        if not change.changes and not change.recheck:
            raise DomainError("SHOP_BUDGET_CHANGE_UNVERIFIED", 409)
        cap = prior_cap
    for edit in change.changes:
        label = normalized(edit.product).strip()
        exact = [
            item
            for item in items
            if label in {normalized(item["product"]), normalized(names.get(item["product"], ""))}
        ]
        matches = exact or [
            item
            for item in items
            if label in normalized(names.get(item["product"], item["product"]))
        ]
        if len(matches) > 1:
            raise DomainError("SHOP_EDIT_ITEM_AMBIGUOUS", 409)
        if not matches:
            if edit.action != "add":
                raise DomainError("SHOP_EDIT_ITEM_NOT_FOUND", 409)
            items.append(
                {
                    "product": edit.product.strip(),
                    "quantity": edit.quantity,
                    "required_attributes": dict(edit.required_attributes),
                }
            )
            continue
        item = matches[0]
        if edit.required_attributes:
            required = {normalized(k): normalized(v) for k, v in edit.required_attributes.items()}
            existing = {
                normalized(k): normalized(v) for k, v in item.get("required_attributes", {}).items()
            }
            if any(k in existing and existing[k] != v for k, v in required.items()):
                raise DomainError("SHOP_EDIT_ITEM_AMBIGUOUS", 409)
            item["required_attributes"] = {**existing, **required}
        if edit.action == "add":
            count = item.get("quantity", 1) + edit.quantity
        elif edit.action == "subtract":
            count = item.get("quantity", 1) - edit.quantity
        else:
            count = edit.quantity or 0
        if not 0 <= count <= MAX_QUANTITY:
            raise DomainError("SHOP_QUANTITY_LIMIT", 409)
        if count:
            item["quantity"] = count
        else:
            items.remove(item)
    if len(items) > MAX_LINES:
        raise DomainError("SHOP_BASKET_LINE_LIMIT", 409)
    return (ShopQuery(items=items, currency="HKD", budget_minor=cap) if items else None), names


def has_basket(service, principal, chat):
    if not service.enabled or not chat or not principal or principal.get("kind") != "owner":
        return False
    owner = service.owner(principal)
    with service.store.connection() as db:
        return service.has_chat(db, owner, chat.id, chat.task_id)


def select_basket(db, owner, chat, reference, now):
    scope = " WHERE owner=? AND chat=? AND json_extract(data,'$.task_id') IS ?"
    params = (owner, chat.id, chat.task_id)
    clause = " AND id=?" if reference else ""
    # A tab can still hold yesterday's quote before its next read marks it expired.
    records = db.execute(
        """SELECT data,serial,
           CASE WHEN json_extract(data,'$.state')='expired' OR
                      (json_extract(data,'$.state') IN ('quoted','reprice') AND
                       json_extract(data,'$.expires')<=?) THEN 1 ELSE 0 END AS expired
           FROM sandbox_shop_orders"""
        + scope
        + " AND "
        + EDITABLE_SQL
        + clause
        + " ORDER BY expired, rowid DESC LIMIT 2",
        (iso(now), *params, *([reference.id] if reference else [])),
    ).fetchall()
    if not records:
        if reference:
            raise DomainError("SHOP_REVIEW_CHANGED", 409)
        last = db.execute(
            "SELECT json_extract(data,'$.state') FROM sandbox_shop_orders"
            + scope
            + " ORDER BY rowid DESC LIMIT 1",
            params,
        ).fetchone()
        if last and last[0] in {
            "completed",
            "refunded",
            "partially_refunded",
            "refund_pending",
            "refund_review",
            "refund_retry",
        }:
            raise DomainError("SHOP_BASKET_ALREADY_PAID", 409)
        if last and last[0] in {"submitting", "checking", "unverified", "retry"}:
            raise DomainError("SHOP_CHECK_ORIGINAL_ORDER", 409)
        if last and last[0] == "choosing":
            raise DomainError("SHOP_SELECT_PRODUCT_FIRST", 409)
        raise DomainError("SHOP_NO_UNPAID_BASKET", 409)
    if len(records) == 2 and records[0]["expired"] == records[1]["expired"]:
        raise DomainError("SHOP_SELECT_EDITABLE_BASKET", 409)
    row = {**json.loads(records[0]["data"]), "_serial": records[0]["serial"]}
    if reference and row["version"] != reference.version:
        raise DomainError("SHOP_REVIEW_CHANGED", 409)
    return row


def revise(service, change, principal, chat, key, words, reference=None):
    owner = service.owner(principal)
    if chat.owner != owner:
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    op = "shop-edit/" + hashlib.sha256(encode([owner, chat.id, key]).encode()).hexdigest()
    signature = hashlib.sha256(
        encode([change.model_dump(), words, reference.model_dump() if reference else None]).encode()
    ).hexdigest()

    def reserve(db):
        row = select_basket(db, owner, chat, reference, service.store.clock())
        if row.get("edit_needs_clarification") and not change.changes:
            monetary = row.get("unavailable_reason") in {
                "SHOP_BUDGET_CHANGE_UNVERIFIED",
                "SHOP_CURRENCY_UNAVAILABLE",
            }
            if not (monetary and change.currency == "HKD" and change.budget_minor is not None):
                return {"cart_id": row["id"]}
        blocked = None
        try:
            target, names = changed_basket(row, change, words)
        except DomainError as error:
            # The buyer has identified this basket and requested a change. An
            # old tab must not be able to pay it while the change is unresolved.
            items, names, cap = current_basket(row)
            if change.currency == "HKD" and change.budget_minor is not None:
                cap = change.budget_minor if cap is None else min(cap, change.budget_minor)
            target = ShopQuery(items=items, currency="HKD", budget_minor=cap)
            blocked = error.code
        if row.get("quote"):
            row["previous"] = row["quote"]
        row.update(
            quote=None,
            approved=None,
            active_edit=op,
            edit_needs_clarification=bool(blocked),
            edit_names=names,
            receipt=None,
            request=target.model_dump(exclude_none=True) if target else None,
            state="edit_unavailable" if blocked else "revising" if target else "cancelled",
            version=row["version"] + 1,
        )
        for field in (
            "catalogue",
            "alternatives",
            "last_choice",
            "last_review",
            "checkout_change",
            "unavailable_product",
            "unavailable_reason",
        ):
            row.pop(field, None)
        if blocked:
            row["unavailable_reason"] = blocked
        service._write_row(db, row)
        return {"cart_id": row["id"]}

    with service.lock:
        started = service.store.operation(
            op,
            {"change_hash": signature},
            reserve,
            authorize=lambda db: service.runtime.personal_context.require_owner_transaction(
                db, principal
            ),
        )
        row = service._get(started["cart_id"], owner, chat.id)
        if row.get("active_edit") != op or row["state"] != "revising":
            return row
        try:
            target = ShopQuery.model_validate(row["request"])
            fresh = service.prepare(target, original=row)["shop_quote"]
        except DomainError as error:
            row.update(state="edit_unavailable", unavailable_reason=error.code)
        else:
            row.update(
                request=fresh.get("request", row["request"]),
                expires=iso(service.store.clock() + timedelta(minutes=15)),
            )
            if "alternatives" in fresh:
                row.update(
                    state="choosing",
                    alternatives=fresh["alternatives"],
                    unavailable_product=fresh["unavailable_product"],
                )
            else:
                row.update(
                    state="quoted",
                    quote={
                        k: v
                        for k, v in fresh.items()
                        if k not in {"request", "merchant_enrolment", "checkout_basis"}
                    },
                )
        with service.store.connection(write=True) as db:
            service.runtime.personal_context.require_owner_transaction(db, principal)
            row["version"] += 1
            service._write_row(db, row)
        return row
