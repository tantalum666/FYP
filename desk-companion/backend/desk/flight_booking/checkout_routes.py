"""The only financial entry point is an explicit, versioned confirmation in the private form."""

import ipaddress
from typing import Annotated, Literal
from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import JSONResponse
from . import nuitee_checkout
from pydantic import Field

from ..conversation import memory_context
from ..schemas import StrictModel
from ..store import DomainError


class SourceChoice(StrictModel):
    conversation_id: str | None = Field(default=None, max_length=128)
    task_id: str | None = Field(default=None, max_length=64)
    proposal_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    job_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class Action(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    version: int = Field(strict=True, ge=1)
    action: Literal[
        "search", "select", "status", "verify_seller", "verify_original", "other_offers", "refund_quote",
        "calendar_preview", "calendar_save", "fare_price", "fare_duration", "fare_both"
    ]
    share_seller_page: bool = Field(default=False, strict=True)
    preference_pick: bool = Field(default=False, strict=True)
    nonstop_only: bool = Field(default=False, strict=True)
    number: int | None = Field(default=None, strict=True, ge=1, le=8)


class CardApproval(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    version: int = Field(strict=True, ge=1)
    amount_minor: int = Field(strict=True, gt=0)
    currency: Literal["HKD"]
    confirm_purchase: Literal[True]


class CalendarCleanup(StrictModel):
    conversation_id: str = Field(min_length=1,max_length=128)
    version: int = Field(strict=True,ge=1)
    token: str = Field(pattern=r"^[a-f0-9]{64}$")


class CancellationApproval(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    version: int = Field(strict=True, ge=1)
    expires: str = Field(min_length=10,max_length=64)
    currency: Literal["HKD"]
    refund_minor: int = Field(strict=True,ge=0)
    penalty_minor: int = Field(strict=True,ge=0)
    confirm_cancel_all_test_tickets: Literal[True]
    accept_possible_zero_refund: Literal[True]


class Confirm(CardApproval):
    passengers: list[dict[str, Annotated[str, Field(max_length=200)]]] = Field(
        min_length=1, max_length=9
    )
    contact_email: str = Field(min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def require_secure_form(request):
    if request.url.scheme != "https":
        try:
            local = ipaddress.ip_address(request.client.host).is_loopback
        except (ValueError, AttributeError):
            local = False
        if not local or request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise DomainError("FLIGHT_SECURE_FORM_REQUIRED", 403)


def routes(runtime, authenticated):
    router = APIRouter(prefix="/flight-checkouts")
    service = runtime.live_flight_checkouts

    def who(request: Request, principal=Depends(authenticated)):
        scoped = {**principal, "session": request.cookies.get("desk_companion_session")}
        service.owner(scoped)
        return scoped

    @router.post("/source")
    def select_source(req: SourceChoice, principal=Depends(who)):
        if bool(req.proposal_id) == bool(req.job_id):
            raise DomainError("FLIGHT_SOURCE_NOT_FOUND", 422)
        if req.task_id:
            from ..conversation import task_context

            task_context(runtime, principal, req.task_id)
        chats = runtime.voice.conversations
        revision, _ = memory_context(runtime, True)
        try:
            chat = chats.open(principal, revision, req.conversation_id, task_id=req.task_id)
        except DomainError as error:
            if error.code != "CONVERSATION_NOT_FOUND":
                raise
            recover = service.can_resume(principal, req.conversation_id, None, req.task_id)
            chat = chats.open(
                principal,
                revision,
                req.conversation_id if recover else None,
                task_id=req.task_id,
                recover_review=recover,
            )
        pid = req.proposal_id
        if req.job_id:
            with runtime.store.connection() as db:
                found = db.execute(
                    """SELECT p.id FROM assistant_proposals p JOIN operations o
                    ON o.id='browser-research/prepare/' || p.id JOIN computer_jobs j
                    ON j.id=json_extract(o.response,'$.job.id') WHERE p.kind='browser_research' AND j.id=?
                    AND json_extract(j.request,'$.session_hash')=? AND json_extract(j.request,'$.task_id') IS ?
                    AND json_extract(j.request,'$.quote_request.provider')='kiwi'""",
                    (req.job_id, chat.owner, chat.task_id),
                ).fetchone()
            if not found:
                raise DomainError("FLIGHT_SOURCE_NOT_FOUND", 404)
            pid = found["id"]
        return {
            "conversation_id": chat.id,
            "live_flight_checkout": service.start(principal, chat, pid),
        }

    @router.get("/{ident}")
    def get(ident: str, conversation_id: str, principal=Depends(who)):
        return service.view(principal, conversation_id, ident)

    @router.post("/{ident}/actions")
    def act(ident: str, req: Action, principal=Depends(who)):
        if (req.preference_pick or req.nonstop_only) and req.action not in {"fare_price","fare_duration","fare_both"}:
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED",409)
        return service.action(
            principal,
            req.conversation_id,
            ident,
            req.action,
            req.version,
            req.number,
            req.share_seller_page,
            **({"preference_pick":req.preference_pick,"nonstop_only":req.nonstop_only} if req.action.startswith("fare_") else {}),
        )

    @router.post("/{ident}/test-card")
    def confirm_test_card(ident: str, req: CardApproval, request: Request, principal=Depends(who)):
        require_secure_form(request)
        result = nuitee_checkout.start(service, principal, req.conversation_id, ident, req.version,
                                       req.amount_minor, req.currency)
        return JSONResponse(result, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})

    @router.post("/{ident}/agency-test-purchase")
    def confirm_agency_purchase(ident: str, req: CardApproval, request: Request, background: BackgroundTasks, principal=Depends(who)):
        require_secure_form(request)
        defer = "respond-async" in {v.strip().lower() for v in request.headers.get("prefer","").split(",")}
        result = nuitee_checkout.start(service, principal, req.conversation_id, ident, req.version,
                                       req.amount_minor, req.currency, agency=True, defer=defer)
        if defer and result["view"]["state"] in service.follow_states:
            background.add_task(service.finish_approved, ident, service.owner(principal), req.conversation_id)
            return JSONResponse(result["view"], status_code=202, background=background, headers={
                "Cache-Control": "no-store", "Preference-Applied": "respond-async",
            })
        return JSONResponse(result["view"], headers={"Cache-Control": "no-store"})

    @router.post("/{ident}/agency-test-cancellation")
    def cancel_agency(ident: str, req: CancellationApproval, request: Request, principal=Depends(who)):
        from . import agency_cancellation
        require_secure_form(request)
        view = agency_cancellation.confirm(service,principal,req.conversation_id,ident,req)
        return JSONResponse(view,headers={"Cache-Control":"no-store"})

    @router.post("/{ident}/cancelled-calendar")
    def remove_cancelled_events(ident:str, req:CalendarCleanup, principal=Depends(who)):
        from . import cancelled_calendar
        return cancelled_calendar.remove(service,principal,req.conversation_id,ident,req.version,req.token)

    @router.post("/{ident}/confirm")
    def pay(ident: str, req: Confirm, request: Request, principal=Depends(who)):
        require_secure_form(request)
        return service.confirm(
            principal,
            req.conversation_id,
            ident,
            req.version,
            req.amount_minor,
            req.currency,
            req.passengers,
            req.contact_email,
        )

    return router
