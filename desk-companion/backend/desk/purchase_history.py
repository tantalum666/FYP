"""Owner-only purchase receipts from original conversations, without financial actions."""

from datetime import UTC, datetime
import json
from pathlib import Path
import re
import unicodedata

from .calendar import iso
from . import checkout_handoff
from .conversation import Conversations, task_context
from .flight_booking import agency_checkout, issued_calendar, nuitee_checkout
from .flight_booking.nuitee_sandbox import AGENCY_SETTLEMENT
from .store import DomainError
from .merchant_sites import owner_checkout


# These table and column expressions are fixed by the application. Old records can
# lack a purchase timestamp. Do not show a search expiry as the time a buyer paid.
SOURCES = {
    owner_checkout.SOURCE: ("site_offer_reviews", "$.opened_at", "CAST(json_extract(data,'$.opened_at') AS INTEGER)", 9),
    "market_test": ("site_offer_reviews", "$.approved", "CAST(json_extract(data,'$.submitted_at') AS INTEGER)", 8),
    "woo_demo": ("site_offer_reviews", "$.approved", "CAST(json_extract(data,'$.submitted_at') AS INTEGER)", 6),
    "mews_demo": ("site_offer_reviews", "$.approved", "CAST(json_extract(data,'$.submitted_at') AS INTEGER)", 7),
    "shopify": (
        "shopify_test_checkouts",
        "$.approved",
        "CAST(json_extract(data,'$.submitted_at') AS INTEGER)",
        5,
    ),
    "shop": (
        "sandbox_shop_orders",
        "$.approved",
        "CAST(json_extract(data,'$.submitted_at') AS INTEGER)",
        1,
    ),
    "air": (
        "live_flight_checkouts",
        "$.approved_minor",
        "CAST(strftime('%s',json_extract(data,'$.purchase_at')) AS INTEGER)",
        2,
    ),
    "flight_sandbox": (
        "sandbox_flight_bookings",
        "$.approved",
        "CAST(strftime('%s',json_extract(data,'$.purchase_at')) AS INTEGER)",
        3,
    ),
    "hotel": (
        "sandbox_hotel_checkouts",
        "$.approved",
        "CAST(strftime('%s',json_extract(data,'$.purchase_at')) AS INTEGER)",
        4,
    ),
}
FILTERS = {
    "all": tuple(SOURCES),
    "shop": ("shop", "shopify", "woo_demo", "market_test", owner_checkout.SOURCE),
    "flights": ("air", "flight_sandbox"),
    "hotels": ("hotel", "mews_demo"),
}
SUBMITTED = (
    "air_cancel_pending", "air_refund_pending", "air_cancelled", "air_cancel_attention",
    "completed",
    "confirmed",
    "partially_refunded",
    "refunded",
    "refund_pending",
    "refund_review",
    "refund_retry",
    "checking",
    "submitting",
    "processing",
    "uncertain",
    "submit_unknown",
    "awaiting_settlement",
    "retry",
    "held",
    "bank_approval",
    "ticketed_payment_pending",
    "paid_pending_ticket",
    "failed",
    "unverified",
    "needs_attention",
)
CURSOR = re.compile(r"([0-9]{1,12})\.([1-9])\.([a-f0-9]{32})")
DEMO_SOURCES = {"woo_demo": "woo", "mews_demo": "mews", "market_test": "market_test"}


def amount(value):
    return value if type(value) is int and value >= 0 else None


def owner_scope(runtime, principal, task_id):
    if not principal or principal.get("kind") != "owner":
        raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
    if task_id:
        task_context(runtime, principal, task_id)
    return Conversations.owner(principal)


def included_states(source):
    return owner_checkout.STATES if source == owner_checkout.SOURCE else SUBMITTED


def source_select(source, *, shared=False):
    table, approval, clock, rank = SOURCES[source]
    scope = "owner=?"
    pending = ""
    if shared and source in {"air", "hotel", "shopify", owner_checkout.SOURCE, *DEMO_SOURCES}:
        scope = f"(owner=? OR {checkout_handoff.SHARED})"
        if source in {"air", "hotel"}:
            pending = f" OR ({checkout_handoff.SHARED} AND json_extract(data,'$.state')='card_pending')"
    if source in DEMO_SOURCES or source == owner_checkout.SOURCE:
        scope += f" AND json_extract(data,'$.source')='{DEMO_SOURCES.get(source, source)}'"
        scope += " AND json_extract(data,'$.epoch')=(SELECT epoch FROM personal_settings WHERE id=1)"
    return (
        f"SELECT '{source}' AS kind, {rank} AS rank, id, owner, chat, serial, data, COALESCE({clock},0) AS stamp "
        f"FROM {table} WHERE {scope} AND chat<>'' AND json_extract(data,'$.task_id') IS ? "
        f"AND json_type(data,'{approval}')='integer' AND json_extract(data,'{approval}')>0 "
        "AND (json_extract(data,'$.state') IN (" + ",".join("?" for _ in included_states(source)) + ")" + pending + ")"
    )


def lines_of(quote):
    terms = quote.get("terms") or {}
    names = quote.get("item_names") or {}
    lines = terms.get("items") or ([terms] if terms.get("sku") else [])
    return [
        {
            "name": names.get(str(i.get("product_id"))) or quote.get("name") or i.get("sku"),
            "quantity": i.get("quantity"),
            "sku": i.get("sku"),
        }
        for i in lines
    ]


def can_repeat_shop(row):
    quote = row.get("quote") or {}
    receipt = row.get("receipt") or {}
    total = (quote.get("terms") or {}).get("total_minor")
    return (row["state"] in {"completed", "refunded", "partially_refunded"}
            and not row.get("receipt_stale") and not receipt.get("last_verified")
            and receipt.get("test_mode") is True and type(total) is int and total > 0
            and receipt.get("charged_minor") == total and bool(lines_of(quote)))


def selected_offer(row):
    selected, offers = row.get("selected"), row.get("offers") or []
    return offers[selected - 1] if type(selected) is int and 1 <= selected <= len(offers) else {}


def describe(source, row, stamp, *, detail=False):
    if source == owner_checkout.SOURCE:
        return owner_checkout.history(row, stamp, detail=detail)
    receipt = row.get("receipt") or {}
    approved = amount(row.get("approved" if source != "air" else "approved_minor"))
    charged = amount(receipt.get("charged_minor"))
    held = amount(receipt.get("held_minor"))
    result = {
        "source": source,
        "id": row["id"],
        "status": "checking",
        "currency": receipt.get("currency") or "HKD",
        "approved_minor": approved,
        "charged_minor": charged,
        "held_minor": held,
        "at": iso(datetime.fromtimestamp(stamp, UTC)) if stamp else None,
    }
    if source in DEMO_SOURCES:
        offer = row["selected"]
        result.update(provider=source, currency=offer["currency"], can_verify=True,
                      status="test_unverified", charged_minor=None, held_minor=None)
        valid = (row["state"]=="confirmed" and bool(receipt.get("number"))
                 and offer["total_minor"]==approved)
        if source == "market_test":
            from .merchant_sites.marketplace import Listing
            item = Listing.from_offer(offer)
            result.update(products=[offer["title"]], product_count=1, test_quantity=offer["units"])
            if detail:
                result.update(item_url=item.url, market=item.market, options=offer["options"])
            if valid:
                phase = receipt["phase"]
                result.update(status="zinc_"+phase, test_total=receipt.get("total_minor"),
                              test_fees=receipt.get("fee_minor"), held_minor=receipt.get("held_minor"),
                              charged_minor=receipt.get("captured_minor") if receipt["paid"] else None)
                if detail:
                    result["merchant_order"]=receipt["number"]
        elif source == "woo_demo":
            result.update(products=[offer["title"]], product_count=1, test_quantity=offer["units"])
            if detail:
                result["items"]=[{"name":offer["title"],"sku":offer["sku"],"quantity":offer["units"]}]
            if valid and receipt.get("paid") is True:
                result.update(status="woo_simulated", charged_minor=approved)
                if detail:
                    result["merchant_order"]=receipt["number"]
        else:
            query=row["query"]
            result.update(hotel_name="Mews Demo",checkin=query["checkin"],checkout=query["checkout"],
                          adults=query["adults"])
            if detail:
                result["room"]=offer["title"]
            if valid and receipt.get("paid") is False:
                result["status"]="mews_confirmed"
                if detail:
                    result["confirmation"]=receipt["number"]
        return result
    if source == "hotel":
        stay = row["stay"]
        quote = row["quote"]
        received = amount(receipt.get("amount_received_minor"))
        paid = (row["state"] == "completed" and receipt.get("paid") is True
                and approved is not None and quote.get("amount_minor") == approved
                and ("amount_received_minor" not in receipt or received == approved))
        result.update(
            provider="nuitee_hotel",
            hotel_name=quote["name"],
            checkin=stay["checkin"],
            checkout=stay["checkout"],
            adults=stay["adults"],
            can_verify=bool(row.get("reference") and row.get("payment_session")),
            charged_minor=approved if paid else None,
        )
        if paid:
            result["status"] = "hotel_paid"
            # charged_minor remains the matched payment total for older clients.
            # Only the optional received amount is independent evidence of capture.
            result["payment_basis"] = "captured" if received is not None else "intent_and_booking"
            if received is not None:
                result["amount_received_minor"] = received
        elif receipt.get("confirmation"):
            result["status"] = "hotel_confirmed"
        if detail:
            result.update(room=quote.get("room"), confirmation=receipt.get("confirmation"))
    elif source == "shopify":
        result.update(
            provider="shopify_dev", currency=row["currency"], can_verify=True,
            status="shopify_test_paid" if row["state"] == "completed" and charged == approved
            else "shopify_test_pending",
            test_quantity=row["quantity"],
        )
        if detail:
            result.update(merchant_order=receipt.get("order"))
    elif source == "shop":
        quote = row.get("quote") or {}
        lines = lines_of(quote)
        result.update(
            provider="woo_test",
            can_repeat=can_repeat_shop(row),
            products=[line["name"] for line in lines[:2]],
            product_count=len(lines),
            net_minor=amount(receipt.get("net_minor")),
            refund_minor=amount(receipt.get("refunded_minor")),
            can_verify=bool(quote),
        )
        if detail:
            result.update(
                items=lines,
                shipping_minor=amount((quote.get("terms") or {}).get("shipping_minor")),
                merchant_order=receipt.get("order"),
                pending_refund_minor=amount(receipt.get("pending_minor")),
            )
        if row["state"] in {
            "refunded",
            "partially_refunded",
            "refund_pending",
            "refund_review",
            "refund_retry",
            "failed",
        }:
            result["status"] = row["state"]
        elif charged is not None and charged > 0:
            result["status"] = "paid"
    else:
        internal = source == "flight_sandbox"
        offer = (row.get("quote") or {}) if internal else selected_offer(row)
        outbound = (offer.get("segments") if internal else offer.get("outbound")) or []
        inbound = offer.get("inbound") or []
        source_request = (row.get("source") or {}).get("request") or {}
        provider = (
            "letsfg_test"
            if internal
            else "nuitee_agency"
            if row.get("settlement") == AGENCY_SETTLEMENT
            else row.get("provider", "letsfg")
        )
        numbers = [
            n
            for n in receipt.get("ticket_numbers", [])
            if isinstance(n, str) and re.fullmatch("[0-9]{13}", n)
        ]
        result.update(
            provider=provider,
            can_verify=provider == "nuitee_agency" and bool(row.get("card_session")),
            origin=outbound[0]["origin"] if outbound else source_request.get("origin"),
            destination=outbound[-1]["destination"]
            if outbound
            else source_request.get("destination"),
            departure=outbound[0]["departs"][:10] if outbound else source_request.get("departure"),
            return_date=inbound[0]["departs"][:10]
            if inbound
            else source_request.get("return_date"),
            adults=offer.get("adults" if internal else "passenger_count"),
            tickets=len(numbers),
        )
        if internal:
            charged = result["charged_minor"] = amount(row.get("capture"))
        locator = row.get("pnr") if internal else receipt.get("pnr")
        if detail:
            holders = [
                {"name": p["name"], "ticket_number": p["ticket_number"]}
                for p in receipt.get("ticket_holders") or []
                if isinstance(p, dict)
                and isinstance(p.get("name"), str)
                and p.get("ticket_number") in numbers
            ]

            def segments(legs):
                return [
                    {
                        k: leg.get(k)
                        for k in ("origin", "destination", "flight", "departs", "arrives")
                    }
                    for leg in legs
                ]

            result.update(
                pnr=locator,
                ticket_numbers=numbers,
                ticket_holders=holders,
                outbound=segments(outbound),
                inbound=segments(inbound),
                baggage_kg=offer.get("checked_bag_kg"),
                bags=offer.get("checked_bags"),
            )
        if charged is not None and charged > 0:
            result["status"] = (
                "ticketed" if numbers else "booked" if locator else "paid_pending_ticket"
            )
        elif nuitee_checkout.hosted_test_authorized(row):
            result["status"] = "ticketed_authorization_only"
        elif (
            held or receipt.get("processor_status") == "requires_capture" or row["state"] == "held"
        ):
            result["status"] = "ticketed_held" if numbers else "held"
        elif row["state"] == "failed":
            result["status"] = "failed"
    if source == "air" and row.get("cancellation"):
        cancelled=row["cancellation"]
        result.update(status=row["state"], refund_minor=amount(cancelled.get("card_refunded_minor")),
                      net_minor=amount(cancelled.get("net_minor")))
        if detail:
            result["airline_cancel_stage"]=cancelled.get("stage")
            result["airline_cancel_final"]=cancelled.get("final")
    elif row["state"] == "card_pending" and row.get("shared_epoch"):
        result.update(status="payment_unconfirmed", can_verify=False)
    elif receipt.get("last_verified") or row.get("receipt_stale") or row["state"] == "unverified":
        result["status"] = "last_verified"
    elif row["state"] == "needs_attention" and result["status"] == "checking":
        result["status"] = "needs_attention"
    return result


def listing(runtime, principal, task_id=None, kind="all", cursor=None, limit=12):
    owner = owner_scope(runtime, principal, task_id)
    if kind not in FILTERS or type(limit) is not int or not 1 <= limit <= 30:
        raise DomainError("INVALID_PURCHASE_FILTER", 422)
    parts, args = [], []
    for source in FILTERS[kind]:
        parts.append(source_select(source, shared=checkout_handoff.enabled(runtime)))
        args.extend([owner, task_id, *included_states(source)])
    query = "SELECT * FROM (" + " UNION ALL ".join(parts) + ")"
    if cursor:
        match = CURSOR.fullmatch(cursor)
        if not match:
            raise DomainError("INVALID_PURCHASE_CURSOR", 422)
        query += " WHERE (stamp,rank,id)<(?,?,?)"
        args.extend([int(match[1]), int(match[2]), match[3]])
    query += " ORDER BY stamp DESC,rank DESC,id DESC LIMIT ?"
    with runtime.store.connection() as db:
        runtime.personal_context.require_owner_transaction(db, principal)
        rows = db.execute(query, (*args, limit + 1)).fetchall()
        page = rows[:limit]
        return {
            "purchases": [describe(r["kind"], json.loads(r["data"]), r["stamp"]) for r in page],
            **({"reviews": checkout_handoff.pending(runtime, db, task_id, FILTERS[kind])}
               if not cursor and checkout_handoff.enabled(runtime) else {}),
            "next": f"{page[-1]['stamp']}.{page[-1]['rank']}.{page[-1]['id']}"
            if len(rows) > limit
            else None,
        }


def read_row(runtime, principal, task_id, source, ident):
    owner = owner_scope(runtime, principal, task_id)
    if source not in SOURCES or not re.fullmatch("[a-f0-9]{32}", ident):
        raise DomainError("PURCHASE_NOT_FOUND", 404)
    with runtime.store.connection() as db:
        runtime.personal_context.require_owner_transaction(db, principal)
        row = db.execute(
            source_select(source, shared=checkout_handoff.enabled(runtime)) + " AND id=?",
            (owner, task_id, *included_states(source), ident)
        ).fetchone()
        if not row:
            raise DomainError("PURCHASE_NOT_FOUND", 404)
        data=json.loads(row["data"])
        if source == owner_checkout.SOURCE:
            data["_owner_view"] = owner_checkout.public(data, owner, guest=runtime.site_offers.guest.enabled)
        # A saved calendar entry belongs to the owner, independent of which
        # login can manage the ticket. Never expose an unconfirmed preview.
        if source == "air" and (data.get("itinerary_calendar") or {}).get("state") == "saved":
            data["_saved_events"] = issued_calendar.display(runtime.live_flight_checkouts, data, conn=db)
        if row["owner"] == owner and source=="air" and data.get("active") and data.get("settlement")==AGENCY_SETTLEMENT and (
            data["state"]=="completed" or data.get("cancellation")
        ):
            data["_review_conversation"]=row["chat"]
        return data, row["serial"], row["stamp"]


def verify_original(runtime, source, row):
    """Read the existing merchant order and payment. Never advance a pending sale."""
    if source in DEMO_SOURCES:
        from .merchant_sites.service import FAILURES
        try:
            provider = runtime.site_offers.providers[DEMO_SOURCES[source]]
            proof = provider.receipt(row)
        except (DomainError, *FAILURES):
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE",409) from None
        # Zinc independently validates identity and monotone delivery/payment
        # transitions before returning a later observation of the same order.
        if source != "market_test" and row.get("receipt") and row["receipt"]!=proof:
            raise DomainError("PURCHASE_RECORD_CHANGED",409)
        if row.get("receipt")!=proof or row["state"]!="confirmed":
            row.update(receipt=proof,state="confirmed",version=row["version"]+1)
            row.pop("issue",None)
        return None
    if source == "shopify":
        return runtime.shop_catalogue.dev_orders.verify_original(row)
    elif source == "hotel":
        receipt = runtime.hotel_checkouts.verify_booking(row)
        previous = row.get("receipt") or {}
        if not receipt or (
            previous.get("confirmation") and previous["confirmation"] != receipt["confirmation"]
        ) or (previous.get("paid") and not receipt["paid"]):
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
        row.update(receipt=receipt, state="completed" if receipt["paid"] else "confirmed")
    elif source == "shop":
        service = runtime.shop_orders
        receipt = service._provider_for(row).receipt(row["id"], row["quote"])
        if not receipt:
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
        service._apply_receipt(row, receipt)
        if row.get("receipt_stale") or row["state"] == "unverified":
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
    elif source == "air" and row.get("settlement") == AGENCY_SETTLEMENT and row.get("card_session"):
        service = runtime.live_flight_checkouts
        if row.get("cancellation"):
            from .flight_booking import agency_cancellation
            agency_cancellation.reconcile(service, None, row, settle=False, persist=False)
            return
        offer = selected_offer(row)
        session = service.nuitee.unseal(row["card_session"])
        if not session.get("intent"):
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
        paid = service.read_original_payment(session, offer)
        ticket = (
            agency_checkout.ticket_receipt(
                service.nuitee, session, offer, service._offer_query(row, offer)
            )
            if session.get("booking_id")
            else {}
        )
        original = row.get("receipt") or {}
        if (
            (
                original.get("ticket_numbers")
                and ticket.get("ticket_numbers") != original["ticket_numbers"]
            )
            or (
                original.get("charged_minor")
                and paid.get("charged_minor") != original["charged_minor"]
            )
            or (original.get("pnr") and ticket.get("pnr") != original["pnr"])
        ):
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
        row["receipt"] = {**paid, **ticket}
        if ticket and paid.get("charged_minor") == offer["total_minor"]:
            row["state"] = "completed"
    else:
        raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)


def detail(runtime, principal, task_id, source, ident, refresh=False):
    row, serial, stamp = read_row(runtime, principal, task_id, source, ident)
    if source == owner_checkout.SOURCE and refresh:
        raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
    checkout_url = None
    if refresh:
        try:
            checkout_url = verify_original(runtime, source, row)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409) from None
        # Privacy can be changed, a conversation forgotten, or a refund processed
        # while the supplier is answering. Never return the obsolete result.
        previous, latest, _ = read_row(runtime, principal, task_id, source, ident)
        if serial != latest:
            raise DomainError("PURCHASE_RECORD_CHANGED", 409)
        if (source == "shopify" or source in DEMO_SOURCES) and row != previous:
            with runtime.store.connection(write=True) as db:
                runtime.personal_context.require_owner_transaction(db, principal)
                service=runtime.shop_catalogue.dev_orders if source=="shopify" else runtime.site_offers
                if source in DEMO_SOURCES:
                    service._same_scope(db, principal, row)
                service._write_row(db, {**row, "_serial": serial})
    return {
        **describe(source, row, stamp, detail=True),
        **row.get("_saved_events", {}),
        **({"test_checkout_url": checkout_url} if source == "shopify" and checkout_url else {}),
        **({"review_conversation":row["_review_conversation"]} if row.get("_review_conversation") else {}),
        "verified_at": iso(runtime.store.clock()) if refresh else None,
    }


_WORDS = json.loads(
    (Path(__file__).with_name("data") / "purchase-history-language.json").read_text(
        encoding="utf-8"
    )
)
_PATTERNS = {kind: re.compile(_WORDS[kind], re.I) for kind in FILTERS}


def normalize_message(message):
    return unicodedata.normalize("NFKC", message).strip().rstrip("？?。.!！").strip().casefold()


def requested_filter(message):
    words = normalize_message(message)
    return next((kind for kind, pattern in _PATTERNS.items() if pattern.fullmatch(words)), None)


def browses_test_shop(message):
    return normalize_message(message) in _WORDS["browse"]


def repeats_shop(message):
    return bool(re.fullmatch(_WORDS["repeat"], normalize_message(message), re.I))
