"""One reviewed cancellation of the original test booking and its original test-card refund."""

from datetime import datetime, timedelta

from ..calendar import iso
from ..store import DomainError
from .agency_aftercare import original_estimate
from .live_fares import minor_amount
from .nuitee_sandbox import AGENCY_SETTLEMENT, order_reference


PENDING = ("air_cancel_pending", "air_refund_pending")
TERMINAL = ("air_cancelled", "air_cancel_attention")
STATES = {*PENDING, *TERMINAL}
FINAL = {"CANCELLED", "CANCELLED_WITH_CHARGES"}
DESTINATIONS = {
    "original_payment",
    "agency_deposit",
    "bsp_settlement",
    "voucher",
    "manual",
    "unknown",
}
DENY = {
    "LIVE_FLIGHT_REVIEW_CHANGED",
    "FLIGHT_LIVE_REVIEW_CHANGED",
    "PRIVATE_CONTEXT_HIDDEN",
    "COMMERCE_FOLLOW_SCOPE_CHANGED",
    "OWNER_SIGN_IN_REQUIRED",
}


def terms(quote):
    return {
        k: quote.get(k)
        for k in ("currency", "refund_minor", "penalty_minor", "confidence", "destination")
    }


def final_terms(code, reply, offer):
    state = reply.get("status")
    if code == 202 and state == "CONFIRMED":
        return None
    if code != 200 or state not in FINAL:
        raise DomainError("FLIGHT_CANCELLATION_UNVERIFIED", 502)
    refund, penalty = (minor_amount(reply.get(k)) for k in ("refund_amount", "cancellation_fee"))
    if (
        reply.get("currency") != offer["currency"]
        or refund is None
        or penalty is None
        or refund > offer["total_minor"]
        or penalty > offer["total_minor"]
    ):
        raise DomainError("FLIGHT_CANCELLATION_UNVERIFIED", 502)
    destination = reply.get("destination", "unknown")
    if destination not in DESTINATIONS:
        destination = "unknown"
    if reply.get("vouchers"):
        destination = "voucher"
    return {
        "airline_status": state,
        "refund_minor": refund,
        "penalty_minor": penalty,
        "currency": offer["currency"],
        "destination": destination,
    }


def publish(service, principal, row, state, cancellation):
    if row["state"] != state or row.get("cancellation") != cancellation:
        service._write(principal, row, state=state, cancellation=cancellation)
    return service._view(row)


def reconcile(service, principal, row, *, settle, persist=True):
    """Read back first. A read-only caller can never submit a cancellation or refund."""
    if row.get("settlement") != AGENCY_SETTLEMENT or row["state"] not in STATES:
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)

    def finish(state, value):
        if persist:
            return publish(service, principal, row, state, value)
        row.update(state=state, cancellation=value)
        return row

    c = dict(row["cancellation"])
    c.pop("verification_issue", None)
    session = service.nuitee.unseal(row["card_session"])
    offer = row["offers"][row["selected"] - 1]
    now = service.store.clock()
    try:
        book = service.nuitee.booking(session)
        if order_reference(book) != session["order_reference"]:
            raise DomainError("FLIGHT_CANCELLATION_UNVERIFIED", 502)
        state = book.get("status")
        if state not in FINAL:
            if c.get("final") and c.get("stage") in {
                "refunded",
                "no_cash_due",
                "voucher",
                "settlement_to_verify",
            }:
                raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
            c["stage"] = "awaiting_airline"
            c["airline_status"] = "CONFIRMED" if state == "CONFIRMED" else "unconfirmed"
            if state != "CONFIRMED" or now - datetime.fromisoformat(c["requested_at"]) > timedelta(
                days=1
            ):
                return finish("air_cancel_attention", c)
            return finish("air_cancel_pending", c)
        c["airline_status"] = state
        outcome = c.get("final")
        if not outcome or outcome["airline_status"] != state:
            # Booking state establishes cancellation but cannot establish a cash
            # amount. Never substitute the preview when the final reply was lost.
            c["stage"] = "awaiting_final_terms"
            return finish("air_cancel_attention", c)
        due = outcome["refund_minor"]
        if not due:
            c.update(stage="no_cash_due", card_refunded_minor=0, net_minor=offer["total_minor"])
            return finish("air_cancelled", c)
        if outcome["destination"] not in {"original_payment", "agency_deposit"}:
            c["stage"] = (
                "voucher" if outcome["destination"] == "voucher" else "settlement_to_verify"
            )
            return finish("air_cancelled", c)
        can_create = settle and (
            now - datetime.fromisoformat(c["requested_at"]) < timedelta(hours=20)
        )

        def authorize():
            service.authorize_effect(principal, row)

        # A distinct refund key covers this checkout. Stripe is reread even
        # after a lost acknowledgement, worker restart or a second button press.
        card = service.agency_card.cancellation_refund(
            session, offer, due, before_create=authorize if can_create else None
        )
        if card["processor"] == "succeeded":
            c.update(
                stage="refunded",
                card_refunded_minor=card["refunded_minor"],
                net_minor=card["net_minor"],
            )
            return finish("air_cancelled", c)
        if c.get("stage") == "refunded":
            # A transient Stripe read cannot reopen a finished cancellation.
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)
        if card["processor"] in {"failed", "canceled", "requires_action"} or (
            settle and not can_create
        ):
            c["stage"] = "card_needs_attention"
            return finish("air_cancel_attention", c)
        c["stage"] = "awaiting_card"
        return finish("air_refund_pending", c)
    except (DomainError, ValueError, KeyError, TypeError, IndexError) as error:
        if isinstance(error, DomainError) and error.code in DENY:
            raise
        if not persist:
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409) from None
        if row["state"] in TERMINAL and row["cancellation"].get("stage") in {
            "refunded",
            "no_cash_due",
            "voucher",
            "settlement_to_verify",
        }:
            raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409) from None
        c["verification_issue"] = (
            error.code if isinstance(error, DomainError) else "FLIGHT_CANCELLATION_UNVERIFIED"
        )
        if c.get("final"):
            if c["verification_issue"] == "FLIGHT_AGENCY_PAYMENT_UNVERIFIED":
                c["stage"] = "card_needs_attention"
                return finish("air_cancel_attention", c)
            c["stage"] = "awaiting_card"
        # Keep a verified airline result visible if the payment service is unavailable.
        target = "air_refund_pending" if c.get("final") else "air_cancel_pending"
        if now - datetime.fromisoformat(c["requested_at"]) > timedelta(days=1):
            target = "air_cancel_attention"
        return finish(target, c)


def confirm(service, principal, chat, ident, decision):
    with service.lock:
        row = service._get(ident, service.owner(principal), chat)
        if (
            not row.get("active")
            or row.get("settlement") != AGENCY_SETTLEMENT
            or not service.agency_card
            or row.get("provider") != "nuitee_sandbox"
        ):
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        approved = {
            "review_version": decision.version,
            "quote_expires": decision.expires,
            "currency": decision.currency,
            "refund_minor": decision.refund_minor,
            "penalty_minor": decision.penalty_minor,
        }
        if row.get("cancellation"):
            if row["cancellation"].get("decision") != approved:
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            return service._view(row)
        old = row.get("refund_estimate") or {}
        if (
            row["state"] != "completed"
            or row["version"] != decision.version
            or (
                old.get("expires"),
                old.get("currency"),
                old.get("refund_minor"),
                old.get("penalty_minor"),
            )
            != (decision.expires, decision.currency, decision.refund_minor, decision.penalty_minor)
        ):
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        fresh = original_estimate(service, row)
        now = service.store.clock()
        if old["expires"] <= iso(now) or terms(old) != terms(fresh):
            service._write(principal, row, refund_estimate=fresh)
            return service._view(row)
        session = service.nuitee.unseal(row["card_session"])
        offer = row["offers"][row["selected"] - 1]
        payment = service.agency_card.read(session, offer)
        if (
            session.get("settlement") != AGENCY_SETTLEMENT
            or payment.get("charged_minor") != offer["total_minor"]
        ):
            raise DomainError("FLIGHT_AGENCY_PAYMENT_UNVERIFIED", 409)
        with service.store.connection() as db:
            service.runtime.personal_context.require_owner_transaction(db, principal)
            epoch = db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]
        c = {"decision": approved, "stage": "awaiting_airline", "requested_at": iso(now)}
        service._write(
            principal,
            row,
            state="air_cancel_pending",
            cancellation=c,
            agency_recovery_epoch=epoch,
            next_read=now.timestamp() + 45,
            recovery_attempts=0,
        )
        service.authorize_effect(principal, row)
        try:
            code, result = service.nuitee.cancel_agency_booking(session)
            outcome = final_terms(code, result, offer)
            if outcome:
                c = {**c, "final": outcome, "stage": "checking_original"}
                service._write(principal, row, cancellation=c)
        except (DomainError, TypeError, ValueError, KeyError) as error:
            if isinstance(error, DomainError) and error.code in DENY:
                raise
            # The original booking may already have changed. Keep the request
            # journaled and inquire; a retry of this decision cannot cancel again.
        return reconcile(service, principal, row, settle=True)
