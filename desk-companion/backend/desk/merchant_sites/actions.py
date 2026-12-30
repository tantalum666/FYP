"""Only a trusted owner form can submit the selected demo quote, once."""

from typing import Literal
import secrets

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import Field

from ..calendar import iso
from ..flight_booking.checkout_routes import require_secure_form
from ..schemas import StrictModel
from ..store import DomainError
from .request import DEMO, SiteQuery
from . import local_receipts, market_review, owner_checkout, trial_checkout
from .guest_checkout import GuestConsent
from .marketplace import TEST_STORE
from .service import AUTH, FAILURES


class SiteDecision(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    version: int = Field(ge=1, strict=True)
    action: Literal["review", "confirm", "check", "decline", "refresh", "test", "handoff"]
    number: int | None = Field(default=None, ge=1, le=8, strict=True)
    total_minor: int | None = Field(default=None, gt=0, strict=True)
    currency: Literal["HKD", "GBP", "EUR", "USD"] | None = None
    confirm_demo: bool = Field(False, strict=True)
    item: str | None = Field(None, max_length=64, strict=True)
    units: int | None = Field(None, ge=1, le=20, strict=True)


def require(ok):
    if not ok:
        raise DomainError("SITE_REVIEW_CHANGED", 409)


def action(service, principal, ident, decision):
    owner = service.owner(principal)
    chat = decision.conversation_id
    row = service._get(ident, owner, chat)
    service._verify(principal, row)
    require(row["version"] == decision.version)
    if decision.action == "handoff":
        return owner_checkout.selection(service, principal, row, decision)
    if decision.action == "test":
        return market_review.start(service, principal, row, decision)
    market = row["source"] == TEST_STORE
    require(row["source"] in DEMO or market)
    if market and decision.action == "confirm":
        market_review.approve(row, decision)
    else:
        require(decision.item is None and decision.units is None)
    if market:
        require(decision.action in ("confirm", "check", "decline"))
    provider = service.providers.get(row["source"])
    if not (market and decision.action == "decline"):
        require(provider and row["binding"] is not None and row["binding"] == provider.binding())
    unsubmitted = row["state"] in {"offers", "review"}
    if decision.action != "confirm":
        require(
            not decision.confirm_demo and decision.total_minor is None and decision.currency is None
        )
    if decision.action != "review":
        require(decision.number is None)

    def save(*, claim=False):
        with service.store.connection(write=True) as db:
            service._same_scope(db, principal, row)
            if market and claim:
                market_review.prevent_duplicate(db, row)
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
        save(claim=True)
        try:
            order_id = provider.submit(row, check)
            if market:
                row["zinc_id"] = order_id
                save()
        except DomainError as problem:
            if problem.code in AUTH:
                raise
        except FAILURES:
            pass
    service._verify(principal, row)
    try:
        proof = provider.receipt(row)
    except (DomainError, *FAILURES) as problem:
        if market and row.get("receipt"):
            raise DomainError("SITE_UNVERIFIED", 502) from None
        row.pop("receipt", None)
        if getattr(problem, "code", None) == "SITE_BUSY":
            row["issue"] = "busy"
        if market and getattr(problem, "code", None) == "SITE_PROCESSING":
            service._state(row, "checking")
        else:
            service._state(row, "unverified")
    else:
        row.pop("issue", None)
        if market and row.get("receipt") and row["receipt"] != proof:
            row["version"] += 1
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

    @router.get("/zinc/confirm-card")
    def provider_card(principal=Depends(who)):
        return service.guest.frame(principal)

    @router.post("/{ident}/retain")
    def retain_record(
        ident: str,
        payload: local_receipts.Choice,
        request: Request,
        response: Response,
        principal=Depends(who),
    ):
        require_secure_form(request)
        response.headers["Cache-Control"] = "no-store"
        return local_receipts.choose(runtime, principal, request, response, ident, payload)

    @router.post("/{ident}/trial/start")
    def trial_start(
        ident: str, payload: trial_checkout.Approval, request: Request, principal=Depends(who)
    ):
        require_secure_form(request)
        # This test profile is only enrolled in a loopback desk. Never derive a
        # hosted checkout's return URL from an arbitrary forwarded host header.
        require(
            request.url.hostname in {"127.0.0.1", "localhost"}
            and request.url.scheme == "http"
            and request.client.host in {"127.0.0.1", "::1"}
            and not runtime.shared_desk
        )
        origin = (
            "http://" + request.url.hostname + (f":{request.url.port}" if request.url.port else "")
        )
        return private(trial_checkout.begin(service, principal, ident, payload, origin))

    @router.post("/{ident}/trial/check")
    def trial_check(
        ident: str, payload: owner_checkout.Version, request: Request, principal=Depends(who)
    ):
        require_secure_form(request)
        require(not runtime.shared_desk)
        return private(trial_checkout.check(service, principal, ident, payload))

    @router.post("/{ident}/guest/review")
    def guest_review(
        ident: str, payload: owner_checkout.Version, request: Request, principal=Depends(who)
    ):
        require_secure_form(request)
        return private(service.guest.review(principal, ident, payload))

    @router.post("/{ident}/guest/approve")
    def guest_approve(ident: str, payload: GuestConsent, request: Request, principal=Depends(who)):
        require_secure_form(request)
        return private(service.guest.approve(principal, ident, payload))

    @router.post("/{ident}/guest/check")
    def guest_check(
        ident: str, payload: owner_checkout.Version, request: Request, principal=Depends(who)
    ):
        require_secure_form(request)
        return private(service.guest.check(principal, ident, payload))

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

    @router.post("/{ident}/record")
    def decide_record(
        ident: str, payload: owner_checkout.RecordDecision, request: Request, principal=Depends(who)
    ):
        require_secure_form(request)
        return private(owner_checkout.decide(service, principal, ident, payload))

    return router
