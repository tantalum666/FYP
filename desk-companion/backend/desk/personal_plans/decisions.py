"""Validate the active approval, commit supported effects and read back the current record."""

from ..conversation import Conversations, preceding_user
from ..store import DomainError
from . import agenda, records, tracking


def decide(plans, principal, ident, choice, key):
    """Only the authenticated review endpoint can reach this method, never a model call."""
    parent = choice.task_id
    if choice.action == "check":
        with plans.store.connection() as db:
            row = records.owned(plans.runtime, db, principal, parent, ident)
            if row["owner"] != Conversations.owner(principal) and not tracking.is_standing(
                db, ident
            ):
                raise DomainError("PLAN_WATCH_SCOPE_CHANGED", 409)
        tracking.advance(plans.runtime, ident, principal=principal, parent=parent)
        return plans.read(principal, parent, ident)

    def authorize(db):
        plans.runtime.personal_context.require_owner_transaction(db, principal)

    request = records.request_for(principal, ident, choice)
    entry = plans._entry(ident) if choice.action == "save" else None
    with plans.store.connection() as db:
        authorize(db)
        if not (entry and entry.draft.memory):
            _, receipt = plans.store.operation_receipt(db, key, request)
            if receipt:
                return plans._saved(db, principal, parent, receipt["id"])

    chat = plans.runtime.voice.conversations.entries.get(choice.conversation_id)
    scope = None
    if choice.action in {"renew", "save"}:
        if not chat or chat.task_id != parent:
            raise DomainError("PLAN_EXPIRED", 409)
        scope = plans.scope(principal, chat)

    def check(db=None):
        if (
            not entry
            or plans._entry(ident, scope) is not entry
            or (
                preceding_user(chat).get("shown_offer") != ("personal", ident)
                or plans.scope(principal, chat, db) != scope
            )
        ):
            raise DomainError("PLAN_EXPIRED", 409)

    if choice.action == "save":
        check()
        if change := entry.draft.memory:
            service = plans.runtime.memory
            # A memory is the only write in this case. Use its existing version,
            # retention, duplicate and erasure rules inside the same transaction.
            if change["after"] is None:
                service.delete(change["id"], change["version"], key, authorize=check)
            elif change["id"]:
                service.replace(
                    change["id"],
                    change["after"],
                    change["version"],
                    key,
                    origin="assistant_confirmed",
                    authorize=check,
                )
            else:
                service.create(change["after"], key, origin="assistant_confirmed", authorize=check)
            return {
                "id": ident,
                "stage": "preference_saved",
                "forgotten": change["after"] is None,
                "body": change["after"],
                "kind": entry.brief.kind,
            }
        if entry.draft.task is None:
            raise DomainError("VALIDATION_FAILED", 422)
        if choice.calendar or choice.watch:
            agenda.verify(plans.runtime, principal, entry.draft)

    def write(db):
        if choice.action == "save":
            check(db)
            return records.create(plans.runtime, db, entry, principal, choice)
        row = records.owned(plans.runtime, db, principal, parent, ident)
        if scope and plans.scope(principal, chat, db) != scope:
            raise DomainError("PLAN_EXPIRED", 409)
        records.action(plans.runtime, db, row, choice, scope)
        return {"saved": True, "id": ident}

    result = plans.store.operation(key, request, write, authorize=authorize)
    if entry and result["id"] != ident:
        # The next utterance should edit the committed revision. Its preview
        # has a disposable ID, while the plan and task retain their identity.
        turn = preceding_user(chat)
        if turn.get("shown_offer") == ("personal", ident):
            turn["shown_offer"] = ("personal", result["id"])
        with plans.lock:
            plans.reviews.pop(ident, None)
    return plans.read(principal, parent, result["id"])
