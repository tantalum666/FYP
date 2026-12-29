"""One private checkout decision for an opted-in Nuitée traveller test card."""

from datetime import datetime, timedelta
import re

from ..calendar import iso
from ..store import DomainError
from . import agency_checkout, nuitee_fares
from .live_fares import minor_amount
from .nuitee_travellers import assigned_tickets, checked_manifest
from .nuitee_sandbox import (
    AGENCY_SETTLEMENT, CHANGED_CARD_AMOUNT, NAME, RevisedSandboxFare, matches_payment, order_reference,
)

CARD_STATES = {
    "card_pending",
    "ticketed_payment_pending",
    "paid_pending_ticket",
    "reconfirm_original",
}
CONSENT_CHANGES = {RevisedSandboxFare.reason, CHANGED_CARD_AMOUNT}


def hosted_test_authorized(row):
    """Nuitée's hosted flight sandbox issues tickets without capturing the test intent."""
    receipt = row.get("receipt") or {}
    return (
        row.get("provider") == NAME
        and not row.get("settlement")
        and row.get("state") == "ticketed_payment_pending"
        and receipt.get("processor_status") == "requires_capture"
        and not receipt.get("last_verified")
        and bool(receipt.get("pnr") and receipt.get("ticket_numbers"))
        and type(row.get("approved_minor")) is int
        and row["approved_minor"] > 0
        and receipt.get("held_minor") == row["approved_minor"]
        and receipt.get("charged_minor") is None
    )


def _needs_new_decision(row):
    # Older pending receipts stored only the supplier's reason.
    return (
        row.get("approval_invalidated", False)
        or row.get("reason") in CONSENT_CHANGES
        or row["state"] == "reconfirm_original"
    )


def _write_changes(service, principal, row, **fields):
    if any(row.get(key) != value for key, value in fields.items()):
        service._write(principal, row, **fields)


def _pause_payment(service, principal, row, reason, receipt, *, revised_terms=None):
    _write_changes(
        service,
        principal,
        row,
        state="needs_attention",
        reason=reason,
        receipt=receipt,
        approval_invalidated=reason in CONSENT_CHANGES or _needs_new_decision(row),
        revised_terms=revised_terms,
    )


def _read_original_intent(service, principal, row, provider, session, offer):
    try:
        return provider.intent(session, offer)
    except DomainError as error:
        if error.code != CHANGED_CARD_AMOUNT or session.get("booking_id"):
            raise
        _pause_payment(service, principal, row, error.code, {})
        return None


def _check_original_terms(
    service, principal, row, provider, session, offer, receipt, *, releasing_card=False
):
    try:
        if releasing_card and datetime.fromisoformat(session["expires"]) <= service.store.clock():
            raise DomainError("FLIGHT_NUITEE_RECORD_EXPIRED", 409)
        provider.check_session(session, service._offer_query(row, offer), offer)
        return True
    except DomainError as error:
        revised = None
        if isinstance(error, RevisedSandboxFare):
            revised = {
                key: error.offer.get(key)
                for key in (
                    "currency",
                    "fare_minor",
                    "total_minor",
                    "checked_bags",
                    "checked_bag_kg",
                    "outbound",
                    "inbound",
                    "fare_conditions",
                )
            }
        _pause_payment(service, principal, row, error.code, receipt, revised_terms=revised)
        return False


def start(service, principal, chat, ident, version, amount, currency, *, agency=False, defer=False):
    with service.lock:
        row = service._get(ident, service.owner(principal), chat)
        if row.get("provider") != NAME or not row.get("active"):
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        if agency != (row.get("settlement") == AGENCY_SETTLEMENT) or (agency and not service.agency_card):
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        if agency:
            with service.store.connection() as db:
                service.runtime.price_watches.claim_purchase(db,"air",row,read_only=True)
        provider = service.provider_for(row)
        if row["version"] != version or row["state"] not in {
            "review",
            "card_pending",
            "reconfirm_original",
        }:
            return {"view": service._view(row)}
        offer = row["offers"][row["selected"] - 1]
        if (currency, amount) != (offer["currency"], offer["total_minor"]) or not service._payable(
            row, offer
        ):
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        if row["state"] in {"card_pending", "reconfirm_original"}:
            session = provider.unseal(row["card_session"])
            intent = _read_original_intent(service, principal, row, provider, session, offer)
            if intent is None:
                return {"view": service._view(row)}
            if intent["status"] != "requires_payment_method":
                return {
                    "view": reconcile(
                        service,
                        principal,
                        row,
                        intent=intent,
                        approved_again=row["state"] == "reconfirm_original",
                    )
                }
            if not _check_original_terms(
                service,
                principal,
                row,
                provider,
                session,
                offer,
                row.get("receipt") or {},
                releasing_card=True,
            ):
                return {"view": service._view(row)}
            if row["state"] == "reconfirm_original":
                service._write(
                    principal,
                    row,
                    state="card_pending",
                    approval_invalidated=False,
                    revised_terms=None,
                    reason=None,
                )
        else:
            if not service._sync_source(principal, row):
                return {"view": service._view(row)}
            if row["expires"] <= iso(service.store.clock()):
                return {"view": _restart(service, principal, row, "review_expired")}
            if agency:
                if issue := service.test_payment_issue:
                    raise DomainError(issue, 409 if service.test_merchant_expired else 503)
                card = service.agency_card
                if card.enrolment() != row.get("merchant_enrolment"):
                    service._write(principal, row, merchant_enrolment=card.enrolment(),
                                   reason="test_merchant_changed")
                    return {"view": service._view(row)}
                merchant = card.check_enrolment(row["merchant_enrolment"])
            offer = service._refresh_offer(principal, row, row["selected"])
            if offer is None or row["version"] != version:
                return {"view": service._view(row)}
            # A prebook cannot charge a card. The compare-and-swap below commits the
            # original session before the browser receives its test payment material.
            try:
                query = service._offer_query(row, offer)
                session = provider.prebook(query, offer, agency=True) if agency else provider.prebook(query, offer)
            except RevisedSandboxFare as changed:
                choices = list(row["offers"])
                choices[row["selected"] - 1] = changed.offer
                service._write(
                    principal,
                    row,
                    offers=choices,
                    source=service._offer_source(row, changed.offer),
                    state="review" if service._payable(row, changed.offer) else "seller_only",
                    approved_minor=None,
                    reason="terms_changed",
                    receipt={},
                    expires=iso(service.store.clock() + timedelta(minutes=5)),
                )
                return {"view": service._view(row)}
            except DomainError as exc:
                # No payment material has been issued to the browser and only a prebook was attempted.
                return {"view": _restart(service, principal, row, exc.code)}
            if agency:
                return {"view": agency_checkout.approve(
                    service, principal, row, session, offer, merchant=merchant, defer=defer,
                )}
            service._write(
                principal,
                row,
                state="card_pending",
                approved_minor=amount,
                purchase_at=iso(service.store.clock()),
                card_session=provider.seal(session),
            )
        return {
            "view": service._view(row),
            "card": {
                "publishable_key": provider.keys["public"],
                "client_secret": session["secret"],
            },
        }


def _restart(service, principal, row, reason):
    service._write(
        principal,
        row,
        state="source",
        selected=None,
        offers=[],
        receipt={},
        card_session=None,
        approved_minor=None,
        reason=reason,
    )
    return service._view(row)


def _supplier_settlement(book, session, offer):
    """Bind a converted agency settlement separately from the traveller's approved fare."""
    approved, currency = offer["total_minor"], offer["currency"]
    payment = book.get("payment") or {}
    paid = minor_amount(payment.get("amount"))
    if paid is None or payment.get("currency") != currency:
        raise ValueError("Unverified supplier payment currency or amount")
    if paid == approved:
        return {}
    # Nuitée can round converted base fare and taxes separately in the agency
    # order. The customer is charged exactly the whole-journey fare on the review.
    order = book.get("order") or {}
    price = order.get("price") or {}
    pricing = (book.get("journey") or {}).get("pricing") or {}
    display = pricing.get("display") or {}
    if (session.get("settlement") != AGENCY_SETTLEMENT or abs(paid - approved) != 1
            or pricing.get("converted") is not True or book.get("paymentStatus") != "completed"
            or order.get("currency") != currency or price.get("currency") != currency
            or display.get("currency") != currency or minor_amount(display.get("total")) != approved
            or minor_amount(price.get("total")) != paid):
        raise ValueError("Unverified difference between supplier and approved amounts")
    for breakdown in (price, display):
        parts = [minor_amount(breakdown.get("base")), minor_amount(breakdown.get("taxes")),
                 minor_amount(breakdown.get("fees", 0))]
        if None in parts or sum(parts) != paid:
            raise ValueError("The original converted fare components do not reconcile")
    return {"supplier_settled_minor": paid}


def _ticket_receipt(book, session, offer, query):
    price = book.get("pricing") or {}
    supplier_amount = _supplier_settlement(book, session, offer)
    outbound, inbound = nuitee_fares.legs(book["journey"], query)
    if (
        book.get("bookingId") != session["booking_id"]
        or order_reference(book) != session["order_reference"]
        or outbound != offer["outbound"]
        or inbound != offer["inbound"]
        or (minor_amount(price.get("totalAmount")), price.get("currency"))
        != (offer["total_minor"], offer["currency"])
    ):
        raise ValueError("receipt does not belong to the approved itinerary")
    ticket_data = book.get("ticketData") or {}
    entries = ticket_data.get("tickets") or []
    if not isinstance(entries, list):
        raise ValueError("Missing ticket list")
    tickets = [
        t.get("ticketNumber")
        for t in entries
        if isinstance(t, dict)
        and str(t.get("status", "")).casefold() == "issued"
        and isinstance(t.get("ticketNumber"), str)
        and re.fullmatch(r"[0-9]{13}", t["ticketNumber"])
    ]
    holders = []
    # Older one-person replies only contain the ticket number. When the
    # issuer returns identity fields, the ticket itself must match as well.
    identity_fields = {"passengerIndex", "firstName", "lastName", "birthday", "documentNumber"}
    named_tickets = any(isinstance(t, dict) and identity_fields.intersection(t) for t in entries)
    if query.adults > 1 or named_tickets:
        people = checked_manifest(book.get("passengers"), query.adults)
        holders = assigned_tickets(entries, people)
        tickets = [holder["ticket_number"] for holder in holders]
    references = [
        r["airlinePnr"]
        for r in (book.get("airlineLocators") or [])
        if isinstance(r, dict)
        and r.get("airlineCode") == "ND"
        and isinstance(r.get("airlinePnr"), str)
        and re.fullmatch(r"[A-Z0-9]{5,8}", r["airlinePnr"])
    ]
    if (
        book.get("status") == "CONFIRMED"
        and ticket_data.get("ticketedAt")
        and len(tickets) == query.adults
        and references
    ):
        return {"pnr": references[0], "ticket_numbers": tickets, **supplier_amount,
                **({"ticket_holders": holders} if holders else {})}
    return {}


def reconcile(service, principal, row, *, intent=None, approved_again=False):
    """A browser result can prompt this read; it cannot certify payment or ticketing."""
    if not row.get("card_session") or row["state"] in {"completed", "failed"}:
        return service._view(row)
    provider = service.provider_for(row)
    session = provider.unseal(row["card_session"])
    offer = row["offers"][row["selected"] - 1]
    if intent is None:
        intent = _read_original_intent(service, principal, row, provider, session, offer)
    if intent is None:
        return service._view(row)
    state = intent.get("status")
    needs_decision = _needs_new_decision(row)
    if not session.get("booking_id") and state == "canceled":
        service._record(
            principal,
            row,
            {
                "state": "failed",
                "reason": "card_authorization_canceled",
                "processor_status": state,
                "currency": offer["currency"],
            },
        )
        return service._view(row)
    if (
        not session.get("booking_id")
        and state not in {"requires_capture", "succeeded"}
        and not (state == "requires_payment_method" and needs_decision)
    ):
        if state == "requires_payment_method" and row["state"] == "card_pending" and principal:
            return {**service._view(row), "can_retry_test_card": True}
        return service._view(row)

    receipt = {"currency": offer["currency"], "processor_status": state}
    if state == "requires_capture" and matches_payment(intent, offer["total_minor"]):
        receipt["held_minor"] = offer["total_minor"]
    elif state == "succeeded" and type(intent.get("amount_received")) is int:
        receipt["charged_minor"] = intent["amount_received"]

    if not session.get("booking_id"):
        now = service.store.clock()
        if state in {"requires_capture", "succeeded"} and not matches_payment(intent, offer["total_minor"]):
            _pause_payment(service, principal, row, CHANGED_CARD_AMOUNT, receipt)
            return service._view(row)
        if (row.get("book_next_check") or "") > iso(now):
            return service._view(row)
        if not _check_original_terms(service, principal, row, provider, session, offer, receipt):
            return service._view(row)
        if needs_decision and not approved_again:
            # Reading the original payment may restore a quote for review, never the buyer's consent.
            _write_changes(
                service,
                principal,
                row,
                state="reconfirm_original",
                approval_invalidated=True,
                reason=None,
                revised_terms=None,
                receipt=receipt,
            )
            return service._view(row)
        if state == "requires_payment_method":
            return service._view(row)
        # Reserve the only original prebook before posting. The documented idempotent
        # provider operation may recover a lost acknowledgement on that exact prebook.
        service._write(
            principal,
            row,
            state="processing",
            receipt=receipt,
            approval_invalidated=False,
            revised_terms=None,
            reason=None,
            book_next_check=iso(now + timedelta(seconds=30)),
        )
        try:
            session["booking_id"] = provider.book(session)
        except DomainError:
            service._write(
                principal, row, state="uncertain", reason="check_original_booking", receipt=receipt
            )
            return service._view(row)
        service._write(principal, row, card_session=provider.seal(session), book_next_check=None)

    try:
        book = provider.booking(session)
        tickets = _ticket_receipt(book, session, offer, service._offer_query(row, offer))
    except (ValueError, KeyError, TypeError, AttributeError, IndexError):
        service._write(principal, row, state="needs_attention", reason="receipt_mismatch")
        return service._view(row)

    receipt.update(tickets)
    captured = receipt.get("charged_minor") == offer["total_minor"] and state == "succeeded"
    if tickets:
        next_state = "completed" if captured else "ticketed_payment_pending"
    else:
        next_state = "paid_pending_ticket" if captured else "processing"
    if state == "canceled" or (state == "requires_capture" and "held_minor" not in receipt) or (
        state == "succeeded" and "charged_minor" in receipt and not captured
    ):
        next_state = "needs_attention"
    if row["state"] != next_state or row.get("receipt") != receipt:
        service._write(principal, row, state=next_state, receipt=receipt, reason=None)
    return service._view(row)
