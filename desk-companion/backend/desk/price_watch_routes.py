"""Authenticated controls for a price reminder the buyer elected to create."""

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import JSONResponse

from .price_watches import WatchRequest, WatchScope
from .hotel_alerts import reopen
from .flight_booking.checkout_routes import require_secure_form


def routes(runtime, authenticated):
    router = APIRouter(prefix="/api/assistant/price-watches", dependencies=[Depends(authenticated)])

    def who(request: Request, principal=Depends(authenticated)):
        return {**principal, "session": request.cookies.get("desk_companion_session")}

    def result(payload):
        return JSONResponse(payload, headers={"Cache-Control": "no-store"})

    @router.get("")
    def listing(task_id: str | None = None, p=Depends(who)):
        return result(runtime.price_watches.listing(p, task_id))

    @router.post("")
    def create(payload: WatchRequest, p=Depends(who)):
        return result(runtime.price_watches.create(p, payload))

    @router.post("/{ident}/check")
    def check(
        ident: str,
        payload: WatchScope,
        request: Request,
        background: BackgroundTasks,
        p=Depends(who),
    ):
        if "respond-async" in request.headers.get("prefer", "").lower().split(","):
            row = runtime.price_watches.queue_check(p, payload.task_id, ident)
            background.add_task(runtime.price_watches.advance, p, payload.task_id, ident, True)
            return JSONResponse(
                row,
                status_code=202,
                background=background,
                headers={"Cache-Control": "no-store", "Preference-Applied": "respond-async"},
            )
        return result(runtime.price_watches.advance(p, payload.task_id, ident))

    @router.post("/{ident}/stop")
    def stop(ident: str, payload: WatchScope, p=Depends(who)):
        return result(runtime.price_watches.stop(p, payload.task_id, ident))

    @router.post("/{ident}/hotel-review")
    def hotel(ident: str, payload: WatchScope, request: Request, p=Depends(who)):
        require_secure_form(request)
        return result(reopen(runtime.price_watches, p, payload.task_id, ident))

    return router
