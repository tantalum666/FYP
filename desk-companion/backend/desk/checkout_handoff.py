"""Continue one test review on another authenticated client of the same desk.

The remote installation has one owner. Separate login cookies remain independent.
Only a review is moved. The original session's chat, provider handles, approvals,
personal information, browser and model context are never delegated.
"""

import json
import secrets
from typing import Literal

from pydantic import Field

from .calendar import iso
from .conversation import Conversations, task_context
from .flight_booking.nuitee_sandbox import AGENCY_SETTLEMENT, NAME
from .schemas import StrictModel
from .store import DomainError, encode


class ResumeCheckout(StrictModel):
    source: Literal["hotel", "air"]
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    version: int = Field(strict=True, ge=1)
    task_id: str | None = Field(default=None, min_length=1, max_length=64)


def enabled(runtime):
    return bool(getattr(runtime, "shared_desk", None))


def stamp(runtime, db, kind, row):
    # Only new, sandbox-specific rows in a configured single-owner workspace.
    if not enabled(runtime) or kind not in {"LIVE_FLIGHT", "HOTEL", "SHOPIFY"}:
        return
    if kind == "LIVE_FLIGHT" and (
        row.get("provider") != NAME or row.get("settlement") not in {None, AGENCY_SETTLEMENT}
    ):
        return
    row["shared_epoch"] = db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]


# Fixed table/schema paths. Local or previously saved records keep the old login scope.
SHARED = """json_extract(data,'$.shared_epoch')=(SELECT epoch FROM personal_settings WHERE id=1)"""
PENDING = f"""chat<>'' AND {SHARED} AND json_extract(data,'$.task_id') IS ?
    AND json_extract(data,'$.state')='review' AND json_extract(data,'$.expires')>?
    AND json_extract(data,'$.price_watch_origin') IS NULL
    AND json_extract(data,'$.approved') IS NULL AND json_extract(data,'$.approved_minor') IS NULL"""


def _service(runtime, source):
    return runtime.hotel_checkouts if source == "hotel" else runtime.live_flight_checkouts


def _preview(runtime, source, row):
    if not row.get("selected") or row.get("receipt") or row.get("card_session"):
        return None
    if source == "hotel":
        quote = row.get("quote") or {}
        account = runtime.hotel_checkouts.card.account()
        if not row.get("payment_session") or not quote.get("name"):
            return None
        label, date, amount = quote["name"], row["stay"]["checkin"], quote.get("amount_minor")
        version = row["account_version"]
    else:
        if (
            not row.get("active")
            or row.get("provider") != NAME
            or row.get("settlement") not in {None, AGENCY_SETTLEMENT}
            or (
                row.get("settlement") == AGENCY_SETTLEMENT
                and not runtime.live_flight_checkouts.test_purchase_available
            )
            or not row.get("market")
        ):
            return None
        account = runtime.live_flight_checkouts.nuitee.account()
        n = row["selected"]
        if not 1 <= n <= len(row["offers"]):
            return None
        offer = row["offers"][n - 1]
        legs = offer.get("outbound") or []
        if not legs or not offer.get("ready") or offer["currency"] != "HKD":
            return None
        label = legs[0]["origin"] + " → " + legs[-1]["destination"]
        date, amount = legs[0]["departs"][:10], offer.get("total_minor")
        version = offer.get("account_version")
    if (
        not account.get("connected")
        or not version
        or account.get("version") != version
        or type(amount) is not int
        or amount <= 0
    ):
        return None
    return {
        "id": row["id"],
        "source": source,
        "version": row["version"],
        "label": label,
        "date": date,
        "amount_minor": amount,
        "expires": row["expires"],
    }


def pending(runtime, db, task_id, sources):
    """Minimal descriptors only. The normal private checkout owns all money actions."""
    result = []
    now = iso(runtime.store.clock())
    for source in ("hotel", "air"):
        if source not in sources:
            continue
        table = _service(runtime, source).table
        for (raw,) in db.execute(
            f"SELECT data FROM {table} WHERE {PENDING} ORDER BY rowid DESC LIMIT 12",
            (task_id, now),
        ):
            if item := _preview(runtime, source, json.loads(raw)):
                result.append(item)
    return sorted(result, key=lambda item: item["expires"])


def resume(runtime, principal, payload):
    if not enabled(runtime):
        raise DomainError("PURCHASE_NOT_FOUND", 404)
    if payload.task_id:
        task_context(runtime, principal, payload.task_id)
    service = _service(runtime, payload.source)
    owner = Conversations.owner(principal)
    # Same lock order as select/pay. Advancing serial and version invalidates
    # the previous device's open card, including requests already in flight.
    with service.lock, runtime.store.connection(write=True) as db:
        runtime.personal_context.require_owner_transaction(db, principal)
        current = db.execute(
            f"SELECT * FROM {service.table} WHERE id=? AND {PENDING}",
            (payload.id, payload.task_id, iso(runtime.store.clock())),
        ).fetchone()
        if current is None:
            raise DomainError("PURCHASE_RECORD_CHANGED", 409)
        row = json.loads(current["data"])
        if not _preview(runtime, payload.source, row) or row["id"] != payload.id:
            raise DomainError("PURCHASE_RECORD_CHANGED", 409)
        if current["owner"] == owner and (
            payload.version == row["version"]
            or (
                row.get("claimed_from") == payload.version and row["version"] == payload.version + 1
            )
        ):
            # A lost response can only rediscover the same untouched review.
            chat = current["chat"]
        else:
            if row["version"] != payload.version:
                raise DomainError("PURCHASE_RECORD_CHANGED", 409)
            chat = secrets.token_urlsafe(24)
            row.update(version=payload.version + 1, claimed_from=payload.version)
            change = db.execute(
                f"UPDATE {service.table} SET owner=?,chat=?,data=?,serial=serial+1 "
                "WHERE id=? AND serial=? AND owner=? AND chat=?",
                (
                    owner,
                    chat,
                    encode(row),
                    payload.id,
                    current["serial"],
                    current["owner"],
                    current["chat"],
                ),
            )
            if change.rowcount != 1:
                raise DomainError("PURCHASE_RECORD_CHANGED", 409)
    # Invalidate only after commit. This is a refresh hint for the existing
    # workspace stream, never a lookup key or an authorization.
    if current["owner"] != owner:
        runtime.checkout_change = secrets.token_hex(8)
    return {"source": payload.source, "id": payload.id, "chat": chat, "version": row["version"]}
