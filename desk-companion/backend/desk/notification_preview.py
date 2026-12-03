"""Project a currently deliverable inbox receipt onto an operating-system banner."""

from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from .workspace_data import is_quiet


def new_message(ident):
    return {
        "title": "Alice",
        "body": "You have a new message.",
        "body_zh": "你收到一条新消息。",
        "tag": "alice-" + sha256(ident.encode()).hexdigest()[:24],
    }


def web_envelope(ident, preview):
    # A queued push can outlive consent. The worker reads any excerpt from this desk
    # with its current session when the OS is actually ready to display the banner.
    generic = new_message(ident)
    return generic if preview == generic else {**generic, "preview_id": ident}


def _deliverable(runtime, conn, ident):
    settings = runtime.store.settings(conn)
    prefs = runtime.data.preferences(conn)
    if (
        settings["hide_private"]
        or prefs["proactivity"] == "off"
        or is_quiet(prefs, runtime.store.clock().astimezone(ZoneInfo(settings["timezone"])))
    ):
        return None, False
    row = conn.execute(
        """SELECT n.content FROM notice_inbox n JOIN inbox_items i ON i.kind='notice' AND i.item_id=n.id
           WHERE n.id=? AND n.state='open' AND i.state='unread'""", (ident,)
    ).fetchone()
    return (json.loads(row[0]) if row else None), prefs["notification_preview"] == "details"


def notification_preview(runtime, ident):
    generic = new_message(ident)
    with runtime.store.connection() as conn:
        notice, detailed = _deliverable(runtime, conn, ident)
    if not notice or not detailed:
        return generic if notice else None

    kind = notice.get("kind")
    if kind == "initiative":
        current = next(
            (
                row
                for row in runtime.initiative.current(display=True)
                if row.get("notice_id") == ident
                and not any(
                    row.get(key)
                    for key in ("withdrawn", "historical", "acknowledged", "reminder_at")
                )
            ),
            None,
        )
        if not current:
            return None
        en, zh = current.get("message_en"), current.get("message_zh")
    elif kind in {"followup", "mail_followup"}:
        task_id = runtime.notify.owner_projection(notice).get("task_id")
        with runtime.store.connection() as conn:
            row = conn.execute(
                "SELECT data FROM tasks WHERE id=? AND paused=0 AND status IN ('todo','waiting','in_progress')",
                (task_id,),
            ).fetchone()
        if not row:
            return None
        task = json.loads(row[0])
        if task.get("visibility") == "private":
            return generic
        en = zh = task.get("title")
    elif kind in {"memory_morning", "memory_followup"}:
        return generic
    else:
        en, zh = notice.get("body_en"), notice.get("body_zh")

    def excerpt(value, fallback):
        line = " ".join(value.split()) if isinstance(value, str) else ""
        return (line[:157].rstrip() + "…" if len(line) > 160 else line) or fallback

    # Recheck privacy and queue membership after validating a suggestion's sources.
    with runtime.store.connection() as conn:
        notice, detailed = _deliverable(runtime, conn, ident)
    if not notice:
        return None
    return (
        {
            **generic,
            "body": excerpt(en, generic["body"]),
            "body_zh": excerpt(zh, generic["body_zh"]),
        }
        if detailed
        else generic
    )
