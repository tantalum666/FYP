"""Only a trusted owner form can submit the selected demo quote, once."""

from typing import Literal
import secrets

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import Field

from ..calendar import iso
from ..flight_booking.checkout_routes import require_secure_form
from ..schemas import StrictModel
from ..store import DomainError
from .request import DEMO, SiteQuery
from .service import AUTH, FAILURES


class SiteDecision(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1, strict=True)
    action: Literal["review", "confirm", "check", "decline", "refresh"]
    number: int | None = Field(default=None, ge=1, le=8, strict=True)
    total_minor: int | None = Field(default=None, gt=0, strict=True)
    currency: Literal["HKD", "GBP", "EUR", "USD"] | None = None
    confirm_demo: bool = Field(False, strict=True)


def require(ok):
    if not ok:
        raise DomainError("SITE_REVIEW_CHANGED", 409)


def action(service, principal, ident, decision):
    owner = service.owner(principal)
    chat = decision.conversation_id
    row = service._get(ident, owner, chat)
    service._verify(principal, row)
    require(row["source"] in DEMO and row["version"] == decision.version)
    provider = service.providers.get(row["source"])
    require(provider and row["binding"] == provider.binding())
    unsubmitted = row["state"] in {"offers", "review"}
    if decision.action != "confirm":
        require(
            not decision.confirm_demo and decision.total_minor is None and decision.currency is None
        )
    if decision.action != "review":
        require(decision.number is None)

    def save():
        with service.store.connection(write=True) as db:
            service._same_scope(db, principal, row)
            service._write_row(db, row)

    def check():
        fresh = service._get(ident, owner, chat)
        service._verify(principal, fresh)
        require(fresh["_serial"] == row["_serial"] and fresh["binding"] == provider.binding())
        require(fresh["expires"] > iso(service.store.clock()))

    if decision.action == "decline":
        require(unsubmitted)
        service._state(row, "declined")
        save()
        return service._view(row)

    if decision.action == "refresh":
        require(
            row["source"] == "mews"
            and row["state"] == "offers"
            and row.get("issue") == "busy"
            and not row["offers"]
            and not row.get("reference")
        )
        check()
        try:
            offers = provider.offers(SiteQuery.model_validate(row["query"]), row["binding"])
        except DomainError as problem:
            if problem.code != "SITE_BUSY":
                raise
        else:
            row["offers"] = offers
            if offers:
                row.pop("issue")
            else:
                row["issue"] = "no_result"
        check()
        row["version"] += 1
        save()
        return service._view(row)

    if decision.action == "check":
        require(row["state"] in {"checking", "confirmed", "unverified"})
    else:
        require(
            unsubmitted and not row.get("unit_only") and row["expires"] > iso(service.store.clock())
        )
        if decision.action == "review":
            require(decision.number and decision.number <= len(row["offers"]))
            offer = row["offers"][decision.number - 1]
        else:
            require(decision.confirm_demo and row["state"] == "review")
            offer = row["selected"]
            require(
                (decision.total_minor, decision.currency)
                == (offer["total_minor"], offer["currency"])
            )
        try:
            fresh = provider.recheck(SiteQuery.model_validate(row["query"]), offer, row["binding"])
        except DomainError as problem:
            if problem.code != "SITE_BUSY":
                raise
            check()
            row.update(issue="busy", version=row["version"] + 1)
            save()
            return service._view(row)
        row.pop("issue", None)
        check()
        if decision.action == "review" or fresh != offer:
            row.update(
                state="review", selected=fresh, changed=fresh != offer, version=row["version"] + 1
            )
            save()
            return service._view(row)
        # A compare-and-swap claim precedes the first possible external write. The
        # same ref is the only lookup key even after transport loss or restart.
        row.update(
            reference=secrets.token_hex(16),
            approved=fresh["total_minor"],
            submitted_at=int(service.store.clock().timestamp()),
        )
        if getattr(service.runtime, "shared_desk", None):
            # Another login of the same owner may check a submitted order only.
            # The original login keeps sole control of unsubmitted reviews.
            row["shared_epoch"] = row["epoch"]
        service._state(row, "checking")
        save()
        try:
            provider.submit(row, check)
        except DomainError as problem:
            if problem.code in AUTH:
                raise
        except FAILURES:
            pass
    service._verify(principal, row)
    try:
        proof = provider.receipt(row)
    except (DomainError, *FAILURES) as problem:
        row.pop("receipt", None)
        if getattr(problem, "code", None) == "SITE_BUSY":
            row["issue"] = "busy"
        service._state(row, "unverified")
    else:
        row.pop("issue", None)
        row.update(receipt=proof)
        service._state(row, "confirmed")
    save()
    return service._view(row)


def routes(runtime, authenticated):
    router = APIRouter(prefix="/site-offers")
    service = runtime.site_offers

    def who(request: Request, principal=Depends(authenticated)):
        return {**principal, "session": request.cookies.get("desk_companion_session")}

    def private(data):
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    @router.get("/{ident}")
    def view(ident: str, conversation_id: str, principal=Depends(who)):
        return private(service.view(principal, conversation_id, ident))

    @router.post("/{ident}")
    def decide(ident: str, payload: SiteDecision, request: Request, principal=Depends(who)):
        require_secure_form(request)
        try:
            return private(action(service, principal, ident, payload))
        except FAILURES:
            raise DomainError("SITE_UNVERIFIED", 502) from None

    return router
