"""Owner-initiated store checkout ledger. A self report never becomes a merchant receipt."""

from datetime import UTC, datetime
import re
from typing import Literal

from pydantic import Field

from .. import checkout_handoff
from ..calendar import iso
from ..conversation import Conversations
from ..schemas import StrictModel
from ..store import DomainError
from .marketplace import Listing, REGIONS, MARKETPLACES
from .request import SITES
from .stripe_test import TRIAL_STATES

SOURCE = "owner_checkout"
MANUAL = ("chosen", "at_store", "unsure", "reported", "unpaid")
HOSTED = ("requesting", "payment_due", "provider_check", "placed", "provider_failed")
STATES = MANUAL + HOSTED + TRIAL_STATES
CURRENCIES = frozenset(currency for regions in REGIONS.values() for _, currency in regions.values())
OPEN_STATES = {"chosen", "at_store", "unsure", "requesting", "payment_due", "provider_check"}


class Version(StrictModel):
    version: int = Field(ge=1, strict=True)
    task_id: str | None = Field(None, min_length=1, max_length=64)
    item: str = Field(min_length=1, max_length=64, strict=True)
    units: int = Field(ge=1, le=20, strict=True)


class RecordDecision(Version):
    action: Literal["store", "take", "unsure", "unpaid", "reported"]
    actual_minor: int | None = Field(None, ge=1, le=999_999_999, strict=True)
    currency: str | None = Field(None, pattern=r"^[A-Z]{3}$")
    actual_units: int | None = Field(None, ge=1, le=20, strict=True)
    returned_minor: int = Field(0, ge=0, le=999_999_999, strict=True)
    order_tail: str | None = Field(None, pattern=r"^[a-zA-Z0-9]{4}$")
    accept_change: bool = Field(False, strict=True)


def require(ok, code="SITE_REVIEW_CHANGED"):
    if not ok:
        raise DomainError(code, 409)


def selected_item(item, option, n, query):
    return {
        **item.facts(),
        "title": option["title"],
        "seller": option.get("seller", ""),
        "condition": option.get("condition"),
        "variants": bool(option.get("variants")),
        "unit_minor": option.get("unit_minor"),
        "units": n,
        "options": {k: query[k] for k in ("size", "color") if query.get(k)},
    }


def selection(service, principal, row, decision):
    """Save the precise listing before the person leaves the app. No purchase call here."""
    from .market_review import option_for

    with service.lock:
        view = service._view(row)
        require(not view.get("test_requested"), "MARKET_TEST_ONLY")
        item, option, n = option_for(row, view, decision)
        selected = selected_item(item, option, n, view["query"])
        owner = service.owner(principal)
        record = {
            **row,
            "source": SOURCE,
            "selected": selected,
            "choice": decision.number,
            "state": "chosen",
            "editor": owner,
            "version": row["version"] + 1,
            "opened_at": int(service.store.clock().timestamp()),
        }
        shared = checkout_handoff.enabled(service.runtime)
        if shared:
            record["shared_epoch"] = record["epoch"]
        with service.store.connection(write=True) as db:
            service._same_scope(db, principal, record)
            require(row["expires"] > iso(service.store.clock()))
            no_duplicate(db, record, owner, shared)
            service._write_row(db, record)
        return card(service, record, owner)


def amend(service, principal, chat, view, edit, *, test=False):
    """Change only an unlaunched selection from the original list under the same editor."""
    owner = service.owner(principal)
    with service.lock:
        row = service._get(view["id"], owner, chat.id)
        require(row["source"] == SOURCE and row["version"] == view["version"])
        require(row["editor"] == owner and row["state"] == "chosen")
        live = service.links.get(row["id"])
        n = edit.number or row.get("choice", 1)
        units = edit.units or row["selected"]["units"]
        valid = bool(
            live
            and row["expires"] > iso(service.store.clock())
            and 1 <= n <= len(live["offers"])
            and 1 <= units <= 20
        )
        if valid:
            offer = live["offers"][n - 1]
            item = Listing.from_offer(offer)
            old = Listing.from_offer(row["selected"])
            valid = (
                (item.site, item.market) == (old.site, old.market)
                and item.url == offer["url"]
                and units <= (offer.get("listed_units") or 20)
            )
        if test and valid:
            # Only switch an untouched selection to a *new* rehearsal. No authority or
            # provider fields from the real checkout survive the switch.
            from .market_review import rehearsal

            if demo := rehearsal(service, row, item, offer, n, units, live["query"]):
                with service.store.connection(write=True) as db:
                    service._same_scope(db, principal, demo)
                    require(demo["expires"] > iso(service.store.clock()))
                    service._write_row(db, demo)
                return service._view(demo)
            valid = False
        with service.store.connection(write=True) as db:
            service._same_scope(db, principal, row)
            if valid:
                updated = selected_item(item, offer, units, live["query"])
                no_duplicate(
                    db,
                    dict(row, selected=updated),
                    owner,
                    checkout_handoff.enabled(service.runtime),
                )
                row.update(choice=n, selected=updated)
            else:
                # Keep a record, but the previous card can no longer send its order.
                row["state"] = "unpaid"
            row.update(version=row["version"] + 1, updated_at=iso(service.store.clock()))
            service._write_row(db, row)
        return card(service, row, owner) if valid else None


def outstanding(db, owner, shared, *, task=None, all_tasks=False):
    """Only item identifiers are required to resume a pending owner decision."""
    return db.execute(
        """SELECT id, json_extract(data, '$.selected.site') site,
           json_extract(data, '$.selected.market') market, json_extract(data, '$.selected.item_code') item
           FROM site_offer_reviews WHERE chat<>'' AND json_extract(data,'$.source')=?
           AND (owner=? OR (? AND json_extract(data,'$.shared_epoch')=(SELECT epoch FROM personal_settings WHERE id=1)))
           AND json_extract(data,'$.epoch')=(SELECT epoch FROM personal_settings WHERE id=1)
           AND (? OR json_extract(data,'$.task_id') IS ?)
           AND json_extract(data,'$.state') IN ("""
        + ",".join("?" for _ in OPEN_STATES)
        + ")",
        (SOURCE, owner, shared, all_tasks, task, *sorted(OPEN_STATES)),
    )


def no_duplicate(db, row, owner, shared):
    item = Listing.from_offer(row["selected"])
    for active in outstanding(db, owner, shared, all_tasks=True):
        if active["id"] != row["id"] and (active["site"], active["market"], active["item"]) == (
            item.site,
            item.market,
            item.code,
        ):
            raise DomainError("MARKET_ALREADY_OPEN", 409)


def active_refs(service, principal, task):
    owner = service.owner(principal)
    with service.store.connection() as db:
        service.runtime.personal_context.require_owner_transaction(db, principal)
        return {
            (r["site"], r["market"], r["item"]): r["id"]
            for r in outstanding(db, owner, checkout_handoff.enabled(service.runtime), task=task)
        }


def attach_pending(service, principal, row, view):
    if (
        view["source"] in MARKETPLACES
        and view.get("offers")
        and not view.get("native_test")
        and not view.get("test_requested")
    ):
        refs = active_refs(service, principal, row["task_id"])
        view["offers"] = [
            dict(x, open_record=refs.get((x["site"], x["market"], x["item_code"])))
            for x in view["offers"]
        ]
    return view


def has_guest_terms(row):
    """The guest connector quotes US dollar items for domestic US delivery only."""
    x = row["selected"]
    return (
        x["site"] in {"amazon", "ebay"}
        and x["market"] == "US"
        and not x["variants"]
        and type(x.get("unit_minor")) is int
        and x["unit_minor"] > 0
    )


def public(row, owner, *, guest=False):
    item = Listing.from_offer(row["selected"])
    selected = row["selected"]
    editable = row["editor"] == owner
    result = {
        "id": row["id"],
        "version": row["version"],
        "status": row["state"],
        "task_id": row["task_id"],
        "label": SITES[item.site][0],
        "item": item.identity,
        "url": item.url,
        "currency": item.currency,
        "selected": selected,
        "editable": editable,
        "can_take": not editable and row["state"] in MANUAL,
        "can_quote": guest
        and editable
        and row["state"] == "chosen"
        and has_guest_terms(row)
        and not row.get("local_recovered"),
        "at": iso(datetime.fromtimestamp(row["opened_at"], UTC)),
    }
    for k in ("report", "estimate", "provider_result", "updated_at", "trial"):
        if k in row:
            result[k] = row[k]
    if row.get("resume"):
        result["retain_until"] = row["resume"]["until"]
    if row.get("local_recovered"):
        result["recovered"] = True
    return result


def card(service, row, owner):
    details = public(row, owner, guest=service.guest.enabled)
    return {
        "id": row["id"],
        "version": row["version"],
        "source": SOURCE,
        "state": "original",
        "demo": False,
        "kind": "product",
        "expires": row["expires"],
        "label": details["label"],
        "owner_checkout": details,
    }


def history(row, stamp, *, detail=False):
    x = row["selected"]
    summary = {
        "source": SOURCE,
        "id": row["id"],
        "status": row["state"],
        "provider": SOURCE,
        "currency": Listing.from_offer(x).currency,
        "at": iso(datetime.fromtimestamp(stamp, UTC)),
        "products": [x["title"]],
        "seller_site": SITES[x["site"]][0],
        "shop_units": row.get("report", {}).get("units", x["units"]),
        "can_verify": False,
        "charged_minor": None,
        "held_minor": None,
        "approved_minor": None,
    }
    if row.get("report"):
        summary.update(
            reported_minor=row["report"]["amount_minor"],
            currency=row["report"]["currency"],
            reported_returned=row["report"].get("returned_minor", 0),
        )
    if payment := row.get("trial"):
        summary["provider"] = "stripe_trial"
        summary["test_total"] = payment["amount"]
        summary["trial_captured"] = payment.get("captured")
        summary["trial_refunded"] = payment.get("refunded")
    if detail:
        summary["owner_checkout"] = row["_owner_view"]
    return summary


def read(service, principal, ident, change):
    from ..purchase_history import read_row

    owner = service.owner(principal)
    row, serial, _ = read_row(service.runtime, principal, change.task_id, SOURCE, ident)
    row.pop("_owner_view", None)
    row["_serial"] = serial
    item = row["selected"]
    require(
        row["version"] == change.version
        and change.item == Listing.from_offer(item).identity
        and change.units == item["units"]
    )
    if row["editor"] != owner and getattr(change, "action", None) != "take":
        raise DomainError("MARKET_OTHER_LOGIN", 403)
    return row


def save(service, principal, row):
    with service.store.connection(write=True) as db:
        service._same_scope(db, principal, row)
        row["version"] += 1
        row["updated_at"] = iso(service.store.clock())
        service._write_row(db, row)
    return public(row, Conversations.owner(principal), guest=service.guest.enabled)


def decide(service, principal, ident, change):
    """Record one explicit form decision. No card number, full order number or address is accepted."""
    row = read(service, principal, ident, change)
    action = change.action
    require(row["state"] in MANUAL)
    if action != "reported":
        require(
            not change.accept_change
            and not change.returned_minor
            and all(
                v is None
                for v in (
                    change.currency,
                    change.actual_minor,
                    change.actual_units,
                    change.order_tail,
                )
            )
        )
    if action == "take":
        owner = service.owner(principal)
        require(
            checkout_handoff.enabled(service.runtime)
            and row.get("shared_epoch") == row["epoch"]
            and owner != row["editor"]
        )
        row["editor"] = owner
    elif action == "store":
        require(row["state"] == "chosen")
        row["state"] = "at_store"
    elif action == "reported":
        x = row["selected"]
        require(change.actual_minor and change.currency in CURRENCIES and change.actual_units)
        require(
            change.returned_minor <= change.actual_minor
            and (not change.returned_minor or row["state"] == "reported")
        )
        changed = (
            change.units != change.actual_units
            or change.currency != Listing.from_offer(x).currency
            or (
                x.get("unit_minor") is not None
                and x["unit_minor"] * change.units != change.actual_minor
            )
            or row["state"] in ("reported", "unpaid")
        )
        require(not changed or change.accept_change, "MARKET_TOTAL_CHANGED")
        row.update(
            state=action,
            report={
                "currency": change.currency,
                "amount_minor": change.actual_minor,
                "returned_minor": change.returned_minor,
                "units": change.actual_units,
                "order_tail": change.order_tail.upper() if change.order_tail else None,
            },
        )
    else:
        require(row["state"] != "reported" or action == "unpaid")
        require(not (row["state"] == "unpaid" and action == "unsure"))
        row.pop("report", None)
        row["state"] = action
    return save(service, principal, row)


def return_intent(message):
    """Open the private record form on a return. A sentence can never attest payment."""
    if len(message) > 100:
        return False
    text = re.sub(r"\s+", " ", message.strip(" ,，.。！!?？")).casefold()
    return bool(
        re.fullmatch(
            r"(?:刚才|刚|那笔|这个|我|本人|已经|已經|在|从|回到|[网網]站|原站|商城|商家|店[铺舖]|订单|[亚亞][马馬][逊遜]|[虾蝦]皮|amazon|ebay|shopee|[ ,，]){0,20}"
            r"(?:(?:付款|[结結][账帳]|支付|[买買]|[付买買]完|付[过過]?)(?:完|成|好|成功|[钱錢款]){0,3}(?:了|啦)|"
            r"还没[付买][款钱]?|没付[款钱]?了?|已付款|付款完成|不确定是否付款|[记記][录錄](?:下|一下|本次)?(?:付款|支付|订单|購買)|"
            r"[继繼][续續](?:原站|商家)(?:[购購][买買]|付款|[结結][账帳]))"
            r"(?:[，, ]*(?:[帮幫]我)?[记記](?:一下|[录錄]一下|下[来來]|下|好)?(?:这笔|[订訂][单單])?)?"
            r"|(?:i |i've |i have )?(?:just |already )?(?:paid|paid for it|finished checkout|didn't pay|haven't paid)(?: (?:at|on) (?:amazon|ebay|shopee))?"
            r"|(?:resume|record) (?:my )?(?:store |marketplace )?(?:payment|checkout)",
            text,
        )
    )
