"""Reprice an earlier paid basket at its original merchant. The new cart starts unpaid."""

from datetime import timedelta

from .. import purchase_history
from ..calendar import iso
from ..store import DomainError
from .cart_changes import current_basket
from .service import public
from .terms import ShopQuery


def prepare(runtime, principal, chat, original_id, key):
    original, serial, _ = purchase_history.read_row(
        runtime, principal, chat.task_id, "shop", original_id
    )
    if not purchase_history.can_repeat_shop(original):
        raise DomainError("SHOP_REPEAT_PENDING", 409)
    service = runtime.shop_orders
    owner = service.owner(principal)
    items, names, ceiling = current_basket(original)
    query = ShopQuery(items=items, currency="HKD", budget_minor=ceiling)
    prior_price = original["quote"]["terms"]["total_minor"]

    def require_source(db):
        found = db.execute(
            "SELECT 1 FROM sandbox_shop_orders WHERE id=? AND owner=? AND chat<>'' AND serial=? "
            "AND json_extract(data,'$.task_id') IS ?",
            (original_id, owner, serial, chat.task_id),
        ).fetchone()
        if not found:
            raise DomainError("PURCHASE_RECORD_CHANGED", 409)

    try:
        quote = service.prepare(query, original=original)["shop_quote"]
    except DomainError as error:
        if error.code not in {
            "SHOP_OVER_BUDGET",
            "SHOP_DELIVERY_UNAVAILABLE",
            "SHOP_ITEM_UNAVAILABLE",
            "SHOP_AMBIGUOUS",
            "SHOP_NO_MATCH",
            "SHOP_PROVIDER_UNAVAILABLE",
        }:
            raise
        draft = {
            "request": query.model_dump(exclude_none=True),
            "previous_purchase_minor": prior_price,
            "expires": iso(service.store.clock() + timedelta(minutes=15)),
            "next_read": 0,
            "edit_names": names,
            "quote": None,
            "approved": None,
            "receipt": None,
            "unavailable_reason": error.code,
            **{k: original[k] for k in ("merchant_enrolment", "catalogue_items") if k in original},
        }
        return public(
            service.insert(
                draft,
                key,
                principal,
                chat,
                state="edit_unavailable",
                validate_source=require_source,
            )
        )
    return service.attach(
        quote,
        key,
        principal,
        chat,
        previous_purchase_minor=prior_price,
        validate_source=require_source,
    )
