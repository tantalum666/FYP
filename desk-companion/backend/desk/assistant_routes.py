from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse

from . import purchase_history, checkout_handoff
from .assistant import AssistantMessage, ProposalDecision
from .mailbox import proposal_kind, visible_proposals
from .offline_calendar import visible_proposals as visible_calendar_proposals
from .store import DomainError
from .trip_planning.brief import TripFocus
from .chat_attachments import ChatFileUpload, UPLOAD_BYTES
from pydantic import ValidationError


def assistant_routes(runtime, authenticated, operation_id):
    router = APIRouter(prefix="/api/assistant", dependencies=[Depends(authenticated)])

    @router.post("/attachments")
    async def upload_attachment(request: Request, principal=Depends(authenticated)):
        scoped = {**principal, "session": request.cookies.get("desk_companion_session")}
        runtime.text_ai.attachments.require_available(scoped)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > UPLOAD_BYTES:
                raise DomainError("CHAT_FILE_SIZE", 413)
            body.extend(chunk)
        try:
            payload = ChatFileUpload.model_validate_json(bytes(body))
        except ValidationError:
            raise DomainError("CHAT_FILE_FORMAT", 422) from None
        return runtime.text_ai.attachments.upload(payload, scoped)

    @router.delete("/attachments/{conversation_id}")
    def detach_files(conversation_id: str, request: Request, principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        runtime.text_ai.attachments.require_available(who)
        chats = runtime.voice.conversations
        with runtime.text_ai.lock, chats.lock:
            chat = chats.entries.get(conversation_id)
            if not chat or chat.owner != chats.owner(who):
                raise DomainError("CONVERSATION_NOT_FOUND", 404)
            chat.attachments.clear()
            chat.attachment_ids.clear()
        return {"detached": True}

    @router.post("/trip-focus")
    def trip_focus(payload: TripFocus, request: Request, principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        return runtime.trip_plans.focus(who, payload)

    @router.post("/messages")
    def message(
        payload: AssistantMessage,
        request: Request,
        key=Depends(operation_id),
        principal=Depends(authenticated),
    ):
        return runtime.text_ai.message(
            payload,
            key,
            allow_memory=principal["kind"] == "owner",
            principal={**principal, "session": request.cookies.get("desk_companion_session")},
        )

    @router.post("/messages/stream")
    def message_stream(
        payload: AssistantMessage,
        request: Request,
        key=Depends(operation_id),
        principal=Depends(authenticated),
    ):
        stream = runtime.text_ai.event_stream(
            payload,
            key,
            allow_memory=principal["kind"] == "owner",
            principal={**principal, "session": request.cookies.get("desk_companion_session")},
        )
        return StreamingResponse(
            stream,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @router.get("/flight-bookings")
    def flight_bookings(conversation_id: str, request: Request, principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        return {"bookings": runtime.flight_bookings.listing(who, conversation_id)}

    @router.get("/commerce-reviews")
    def commerce_reviews(conversation_id: str, request: Request, principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        return {
            "has_flight_shortlist": runtime.flight_bookings.enabled
            and runtime.flight_bookings.has_shortlist(who, conversation_id),
            "rows": [
                *[dict(row, kind="flight") for row in runtime.flight_bookings.listing(who,conversation_id)],
                *[dict(row, kind="shop") for row in runtime.shop_orders.listing(who,conversation_id)],
            ],
        }

    @router.get("/purchases")
    def purchases(request: Request, kind: str = "all", cursor: str | None = None, task_id: str | None = None,
                  principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        data = purchase_history.listing(runtime, who, task_id, kind, cursor)
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    @router.post("/purchases/resume")
    def resume_checkout(payload: checkout_handoff.ResumeCheckout, request: Request,
                        principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        return JSONResponse(checkout_handoff.resume(runtime, who, payload),
                            headers={"Cache-Control": "no-store"})

    @router.get("/purchases/{source}/{ident}")
    def purchase(source: str, ident: str, request: Request, task_id: str | None = None,
                 verify: bool = False, principal=Depends(authenticated)):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        data = purchase_history.detail(runtime, who, task_id, source, ident, verify)
        return JSONResponse(data, headers={"Cache-Control": "no-store"})

    @router.get("/tool-calls")
    def tool_calls(limit: int = 50, principal=Depends(authenticated)):
        if principal["kind"] != "owner":
            raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
        return {"calls": runtime.assistant.audit.listing(limit)}

    @router.get("/proposals")
    def proposals(request: Request, principal=Depends(authenticated)):
        if principal["kind"] == "display":
            return {"proposals": []}
        principal = {**principal, "session": request.cookies.get("desk_companion_session")}
        proposals = visible_proposals(
            runtime.assistant.proposals(allow_memory=principal["kind"] == "owner"), principal
        )
        proposals = visible_calendar_proposals(proposals, principal)
        if not runtime.personal_context.visible(principal):
            proposals = [
                item
                for item in proposals
                if item.get("kind") not in {"browser_research", "followed_reply_draft"}
            ]
        proposals = runtime.agent_runs.filter_proposals(proposals, principal)
        if principal["kind"] != "owner" or not runtime.store.session_valid(
            principal.get("session")
        ):
            proposals = [item for item in proposals if item.get("kind") != "shopping_advice"]
        return {"proposals": proposals}

    @router.post("/proposals/{proposal_id}/decisions")
    def decide(
        proposal_id: str,
        payload: ProposalDecision,
        request: Request,
        key=Depends(operation_id),
        principal=Depends(authenticated),
    ):
        if principal["kind"] == "display":
            raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
        principal = {**principal, "session": request.cookies.get("desk_companion_session")}
        if (
            proposal_kind(runtime, proposal_id)
            in {"mailbox_reply", "calendar_advice", "email_send", "browser_research", "followed_reply_draft"}
            and principal["kind"] != "owner"
        ):
            raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
        if runtime.shopping.is_proposal(proposal_id):
            signed_in = principal["kind"] == "owner" and runtime.store.session_valid(
                principal.get("session")
            )
            if not signed_in:
                raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
        runtime.agent_runs.require_proposal_access(proposal_id, principal, action=payload.action)
        return runtime.assistant.decide(
            proposal_id, payload.action, key, allow_memory=principal["kind"] == "owner",
            principal=principal, share_screen=payload.share_screen, share_itinerary=payload.share_itinerary,
            follow_mail_thread=payload.follow_mail_thread,
            routine_id=payload.routine_id,
        )

    from .flight_booking.checkout_routes import routes as checkout_routes
    from .hotel_checkout_routes import routes as hotel_routes
    from .merchant_sites.actions import routes as site_routes
    router.include_router(site_routes(runtime, authenticated))
    router.include_router(checkout_routes(runtime, authenticated))
    router.include_router(hotel_routes(runtime, authenticated))
    return router
