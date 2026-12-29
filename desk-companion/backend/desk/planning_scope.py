"""Shared authorization fence for an in-conversation owner preview."""

from typing import NamedTuple

from .calendar import iso
from .conversation import Conversations
from .store import DomainError


class Scope(NamedTuple):
    owner: str
    chat_id: str
    task_id: str | None
    history_epoch: int
    history_generation: int
    settings_version: int
    timezone: str
    google_version: str | None
    revision: str
    memories: tuple


def plan_scope(runtime, principal, chat, db=None):
    if db is None:
        with runtime.store.connection() as conn:
            return plan_scope(runtime, principal, chat, conn)
    runtime.personal_context.require_owner_transaction(db, principal)
    who = Conversations.owner(principal)
    if (
        not who
        or chat.owner != who
        or chat.attachment_ids
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    if chat.task_id:
        from .tasks import OPEN

        if runtime.tasks.get(db, chat.task_id)["status"] not in OPEN:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    state = runtime.home_history._state(db)
    settings = runtime.store.settings(db)
    account = runtime.google.account(db)
    memories = tuple(
        (row["id"], row["version"])
        for row in db.execute(
            "SELECT id, version FROM owner_memories WHERE state='active' "
            "AND (expires_at IS NULL OR expires_at>?) ORDER BY id",
            (iso(runtime.store.clock()),),
        )
    )
    return Scope(
        who,
        chat.id,
        chat.task_id,
        state["epoch"],
        state["generation"],
        settings["version"],
        settings["timezone"],
        account.get("version"),
        chat.revision,
        memories,
    )
