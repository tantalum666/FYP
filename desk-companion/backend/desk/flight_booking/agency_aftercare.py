"""Read a supplier estimate for a ticket already issued to the classroom buyer."""

from datetime import datetime

from ..calendar import iso
from ..store import DomainError
from .agency_checkout import ticket_receipt
from .live_fares import minor_amount
from .nuitee_sandbox import AGENCY_SETTLEMENT


def amount(source, currency):
    display = (source or {}).get("display") or {}
    if not display:
        return None
    value = minor_amount(display.get("amount"))
    if display.get("currency") != currency or value is None:
        raise ValueError("unverified amount")
    return value


def original_estimate(service, row):
    if (
        row.get("settlement") != AGENCY_SETTLEMENT
        or not row.get("active")
        or row["state"] != "completed"
    ):
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
    offer = row["offers"][row["selected"] - 1]
    provider = service.nuitee
    session = provider.unseal(row["card_session"])
    try:
        ticket = ticket_receipt(provider, session, offer, service._offer_query(row, offer))
        if not ticket or ticket["ticket_numbers"] != row["receipt"]["ticket_numbers"]:
            raise ValueError("original ticket changed")
        quote = provider.cancellation_estimate(session)
        # In Nuitée Air the quote's PNR can be the supplier order/confirmation
        # reference. The separate airline locator on the e-ticket is also valid.
        references = {ticket["pnr"].casefold(), session["order_reference"].casefold()}
        if str(quote.get("pnr", "")).casefold() not in references:
            raise ValueError("different ticket")
        at, expiry = (datetime.fromisoformat(quote[field]) for field in ("timestamp", "expiresAt"))
        if not at.tzinfo or not expiry.tzinfo or not at <= service.store.clock() < expiry:
            raise ValueError("expired estimate")
        refund = amount(quote.get("refund"), offer["currency"])
        penalty = amount(quote.get("penalty"), offer["currency"])
        confidence = quote.get("confidence")
        if confidence not in {"confirmed", "estimated", "heuristic", "unknown"} or (
            refund is not None and refund > offer["total_minor"]
        ):
            raise ValueError("invalid estimate")
        estimate = {
            "currency": offer["currency"],
            "refund_minor": refund,
            "penalty_minor": penalty,
            "as_of": iso(at),
            "expires": iso(expiry),
            "confidence": confidence,
        }
        if quote.get("destination") in {
            "original_payment",
            "agency_deposit",
            "bsp_settlement",
            "voucher",
            "manual",
            "unknown",
        }:
            estimate["destination"] = quote["destination"]
    except (KeyError, TypeError, ValueError, AttributeError, IndexError):
        raise DomainError("FLIGHT_REFUND_ESTIMATE_UNVERIFIED", 502) from None
    return estimate


def preview(service, principal, row):
    estimate = original_estimate(service, row)
    if estimate != row.get("refund_estimate"):
        service._write(principal, row, refund_estimate=estimate)
    return service._view(row)
