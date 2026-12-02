"""One buyer decision links the FYP test card and the original Nuitée Air order."""

from datetime import datetime, timedelta

from ..calendar import iso
from ..store import DomainError
from . import nuitee_fares
from .agency_card import payment_reference, verified
from .nuitee_sandbox import AGENCY_SETTLEMENT, PASSENGER, RevisedSandboxFare


def approve(service, principal, row, session, offer):
    card = service.agency_card
    session["merchant"] = card.account()
    session["approved_version"] = row["version"]
    session["approved_at"] = iso(service.store.clock())
    session["binding"] = payment_reference(
        row["id"], row["version"], session, offer, session["merchant"]
    )
    # Commit the decision, test account and original prebook before any financial write.
    service._write(
        principal,
        row,
        state="processing",
        approved_minor=offer["total_minor"],
        card_session=service.nuitee.seal(session),
        reason=None,
        receipt={},
    )
    return reconcile(service, principal, row)


def ticket_receipt(provider, session, offer, query):
    from .nuitee_checkout import _ticket_receipt

    book = provider.booking(session)
    tickets = _ticket_receipt(book, session, offer, query)
    if tickets:
        people = book.get("passengers") or []
        verified(
            len(people) == 1
            and all(
                str(people[0].get(k, "")).casefold() == PASSENGER[k].casefold()
                for k in ("firstName", "lastName", "birthday", "documentNumber")
            )
        )
        verified(
            nuitee_fares.included_bag(book["journey"], offer["currency"])
            == (offer["checked_bags"], offer["checked_bag_kg"] or 0)
        )
    return tickets


def changed_terms(service, session, query, offer):
    if datetime.fromisoformat(session["expires"]) <= service.store.clock():
        return "FLIGHT_NUITEE_RECORD_EXPIRED"
    try:
        service.nuitee.check_session(session, query, offer)
    except DomainError as error:
        if error.code in {RevisedSandboxFare.reason, "FLIGHT_NUITEE_RECORD_EXPIRED"}:
            return error.code
        raise
    return None


def advance(service, principal, row, session, offer):
    card, provider = service.agency_card, service.nuitee
    query = service._offer_query(row, offer)
    now = service.store.clock()
    verified(
        card
        and session["settlement"] == AGENCY_SETTLEMENT
        and row["approved_minor"] == offer["total_minor"]
        and session["binding"]
        == payment_reference(
            row["id"], session["approved_version"], session, offer, session["merchant"]
        )
    )

    def save_session():
        service._write(principal, row, card_session=provider.seal(session))

    if not session.get("intent"):
        # Stripe retains idempotency keys for at least 24 hours. Never replay a
        # lost create after this window or create another intent for this order.
        verified(now - datetime.fromisoformat(session["approved_at"]) < timedelta(hours=23))
        session["intent"] = card.create(session, offer)
        save_session()

    receipt = card.read(session, offer)
    status = receipt["processor_status"]
    if status == "canceled":
        return "failed", receipt, session.get("stop_reason") or "card_authorization_canceled"

    if not session.get("booking_claimed"):
        stop = session.get("stop_reason")
        needs_card = status in {"requires_payment_method", "requires_confirmation"}
        if not stop and needs_card:
            stop = changed_terms(service, session, query, offer)
            if not stop:
                try:
                    card.perform("confirm", session, offer)
                except DomainError as error:
                    if error.code != "FLIGHT_AGENCY_CARD_DECLINED":
                        raise
                    stop = error.code
                receipt = card.read(session, offer)
                status = receipt["processor_status"]
        if not stop and status == "requires_capture":
            # Recheck after the bank response, even when the advertised price
            # stays the same. A different bag or fare cancels this approval.
            stop = changed_terms(service, session, query, offer)
        if stop:
            if session.get("stop_reason") != stop:
                session["stop_reason"] = stop
                save_session()
            if status in {"requires_payment_method", "requires_confirmation", "requires_capture"}:
                card.perform("cancel", session, offer)
                receipt = card.read(session, offer)
            verified(receipt["processor_status"] == "canceled")
            return "failed", receipt, stop
        if status != "requires_capture":
            return "needs_attention", receipt, "check_original_payment"

        # Only this durable, provider-idempotent prebook can be submitted again.
        session["booking_claimed"] = True
        save_session()

    if not session.get("booking_id"):
        verified(status == "requires_capture")
        session["booking_id"] = provider.book(session)
        save_session()

    tickets = ticket_receipt(provider, session, offer, query)
    if not tickets:
        return ("paid_pending_ticket" if status == "succeeded" else "processing"), receipt, None

    receipt.update(tickets)
    if status == "requires_capture":
        # Persist the independent supplier receipt even if the capture reply is lost.
        if row["state"] != "ticketed_payment_pending" or row.get("receipt") != receipt:
            service._write(
                principal, row, state="ticketed_payment_pending", receipt=receipt, reason=None
            )
        card.perform("capture", session, offer)
        receipt = {**card.read(session, offer), **tickets}
    if receipt.get("charged_minor") == offer["total_minor"]:
        return "completed", receipt, None
    return "ticketed_payment_pending", receipt, "check_original_payment"


def reconcile(service, principal, row):
    if not service.agency_card or not row.get("active") or not row.get("card_session"):
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
    if row["state"] == "failed":
        return service._view(row)
    session = service.nuitee.unseal(row["card_session"])
    offer = row["offers"][row["selected"] - 1]
    try:
        state, receipt, reason = advance(service, principal, row, session, offer)
    except (DomainError, ValueError, TypeError, AttributeError, KeyError, IndexError) as error:
        if isinstance(error, DomainError) and error.code in {
            "LIVE_FLIGHT_REVIEW_CHANGED",
            "PRIVATE_CONTEXT_HIDDEN",
        }:
            raise
        # Preserve the last verified ticket and any hold. A new status request
        # checks the original processor and booking, including after a restart.
        receipt = dict(row.get("receipt") or {})
        if receipt:
            receipt["last_verified"] = True
        state = "ticketed_payment_pending" if receipt.get("ticket_numbers") else "uncertain"
        reason = error.code if isinstance(error, DomainError) else "receipt_mismatch"
    if (row["state"], row.get("receipt"), row.get("reason")) != (state, receipt, reason):
        service._write(principal, row, state=state, receipt=receipt, reason=reason)
    return service._view(row)
