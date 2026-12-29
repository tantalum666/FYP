"""No generic write payloads. Effects are bound to a reviewed, server-held plan."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .brief import Decision


def routes(runtime, owner, operation_id):
    router = APIRouter(prefix="/api/assistant/plans")

    def who(request: Request, principal=Depends(owner)):
        return {**principal, "session": request.cookies.get("desk_companion_session")}

    @router.get("/{ident}")
    def read(ident: str, task_id: str | None = None, principal=Depends(who)):
        return JSONResponse(
            runtime.personal_plans.read(principal, task_id, ident),
            headers={"Cache-Control": "no-store"},
        )

    @router.post("/{ident}/decision")
    def decide(ident: str, choice: Decision, principal=Depends(who), key=Depends(operation_id)):
        return JSONResponse(
            runtime.personal_plans.decide(principal, ident, choice, key),
            headers={"Cache-Control": "no-store"},
        )

    return router
