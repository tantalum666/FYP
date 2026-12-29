import json
from fastapi import APIRouter, Depends, Header, Request, Response
from .exchange import BackupInput, ImportApply, ImportFile, ShareInput


def exchange_routes(runtime, authenticated, owner, operation_id):
    router = APIRouter(prefix="/api")

    @router.post("/exchange/ics/preview", dependencies=[Depends(owner)])
    def preview(payload: ImportFile, request: Request, key=Depends(operation_id)):
        return runtime.exchange.preview_ics(payload, key, owner_session=request.cookies["desk_companion_session"])

    @router.post("/exchange/{preview_id}/apply", dependencies=[Depends(authenticated), Depends(owner)])
    def apply(
        preview_id: str,
        payload: ImportApply,
        request: Request,
        key=Depends(operation_id),
    ):
        return runtime.exchange.apply(
            preview_id,
            payload,
            key,
            owner_session=request.cookies["desk_companion_session"],
        )

    @router.post("/exchange/{preview_id}/discard", dependencies=[Depends(owner)])
    def discard(preview_id: str, request: Request, key=Depends(operation_id)):
        return runtime.exchange.discard_file(preview_id, key, request.cookies["desk_companion_session"])

    @router.get("/exchange/calendar.ics", dependencies=[Depends(owner)])
    def export(request: Request):
        return Response(
            runtime.exchange.export_ics(owner_session=request.cookies["desk_companion_session"]),
            media_type="text/calendar",
            headers={"Content-Disposition": 'attachment; filename="desk-calendar.ics"'},
        )

    @router.get("/exchange/backup.json", dependencies=[Depends(owner)])
    def backup(request: Request):
        return Response(
            json.dumps(
                runtime.exchange.backup(owner_session=request.cookies["desk_companion_session"]),
                ensure_ascii=False, indent=2,
            ),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="desk-backup.json"'},
        )

    @router.post("/exchange/backup/preview", dependencies=[Depends(owner)])
    def restore(payload: BackupInput, request: Request, key=Depends(operation_id)):
        review = runtime.exchange.preview_backup(
            payload, key, owner_session=request.cookies["desk_companion_session"]
        )
        # The client needs counts and merge rules, not a duplicate of private
        # job, task, mail and persona contents held in the temporary preview.
        return {**review, "metadata": {
            k: v for k, v in review["metadata"].items() if not k.endswith("_bundle")
        }}

    @router.post("/shares", dependencies=[Depends(owner)])
    def share(payload: ShareInput, key=Depends(operation_id)):
        return runtime.exchange.create_share(payload, key)

    @router.get("/shares", dependencies=[Depends(owner)])
    def shares():
        return {"shares": runtime.exchange.shares()}

    @router.post("/shares/{share_id}/revoke", dependencies=[Depends(owner)])
    def revoke(share_id: str, key=Depends(operation_id)):
        return runtime.exchange.revoke(share_id, key)

    @router.get("/share/view")
    def shared(x_desk_share: str = Header(default="")):
        return runtime.exchange.shared(x_desk_share)

    return router
