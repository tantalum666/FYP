from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import Field

from .flight_booking.checkout_routes import CardApproval, require_secure_form
from .schemas import StrictModel
from .store import DomainError


class HotelAction(StrictModel):
    conversation_id: str = Field(min_length=1, max_length=128)
    version: int = Field(strict=True, ge=1)
    action: Literal["select", "status", "change_dates"]
    checkin: date | None = None
    checkout: date | None = None
    number: int | None = Field(default=None, strict=True, ge=1, le=5)
    nationality: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")


def routes(runtime, authenticated):
    router = APIRouter(prefix="/hotel-checkouts")
    service = runtime.hotel_checkouts

    def who(request: Request, principal=Depends(authenticated)):
        principal = {**principal, "session": request.cookies.get("desk_companion_session")}
        service.owner(principal)
        return principal

    def private(value):
        return JSONResponse(value, headers={"Cache-Control": "no-store"})

    @router.get("/{ident}")
    def view(ident: str, conversation_id: str, principal=Depends(who)):
        return private(service.view(principal, conversation_id, ident))

    @router.post("/{ident}/actions")
    def action(ident: str, payload: HotelAction, request: Request, principal=Depends(who)):
        require_secure_form(request)
        if payload.action == "change_dates" and payload.number and payload.checkin and payload.checkout and not payload.nationality:
            return private(service.change_dates(
                principal, payload.conversation_id, ident, payload.version, payload.number,
                payload.checkin, payload.checkout,
            ))
        if payload.checkin or payload.checkout:
            raise DomainError("HOTEL_INVALID_DATES", 422)
        if payload.action == "select" and payload.number is not None:
            return private(service.select(
                principal, payload.conversation_id, ident, payload.version, payload.number, payload.nationality,
            ))
        if payload.action == "status" and payload.number is None and payload.nationality is None:
            return private(service.status(principal, payload.conversation_id, ident))
        raise DomainError("HOTEL_REVIEW_CHANGED", 409)

    @router.post("/{ident}/test-card")
    def pay(ident: str, payload: CardApproval, request: Request, principal=Depends(who)):
        require_secure_form(request)
        return private(service.start_payment(principal, payload.conversation_id, ident, payload))

    return router
