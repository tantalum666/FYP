"""Owner notification presentation. Read/clear never act on the underlying task or event."""

from typing import Literal
from pydantic import Field
from .schemas import StrictModel


class InboxAction(StrictModel):
    action: Literal["read", "clear"]
    through: int = Field(ge=0, le=2**63 - 1, strict=True)


def install(conn, kind):
    """Stable arrival order covers unseen pages and protects newer arrivals on retries."""
    conn.execute("""CREATE TABLE IF NOT EXISTS inbox_items (
        seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, item_id TEXT NOT NULL,
        state TEXT NOT NULL DEFAULT 'unread', UNIQUE(kind,item_id))""")
    if kind == "calendar":
        table, columns, active, changed = (
            "reminders",
            "version,status",
            "status IN ('due','snoozed')",
            "OLD.version != NEW.version OR OLD.status != NEW.status",
        )
    elif kind == "notice":
        table, columns, active, changed = (
            "notice_inbox",
            "state,source",
            "state='open' AND source IS NULL",
            "OLD.state != NEW.state OR OLD.source IS NOT NEW.source",
        )
    else:
        raise ValueError("Unknown inbox source")
    trigger = "inbox_" + kind
    if conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='trigger' AND name=?", (trigger + "_insert",)
    ).fetchone():
        return
    conn.execute(
        f"INSERT OR IGNORE INTO inbox_items(kind,item_id) SELECT ?,id FROM {table} WHERE {active} ORDER BY rowid",
        (kind,),
    )
    insert = f"INSERT INTO inbox_items(kind,item_id) SELECT '{kind}',id FROM {table} WHERE id=NEW.id AND {active};"
    discard = f"DELETE FROM inbox_items WHERE kind='{kind}' AND item_id=OLD.id;"
    conn.execute(f"CREATE TRIGGER {trigger}_insert AFTER INSERT ON {table} BEGIN {insert} END")
    conn.execute(
        f"CREATE TRIGGER {trigger}_update AFTER UPDATE OF {columns} ON {table} WHEN {changed} BEGIN {discard} {insert} END"
    )
    conn.execute(f"CREATE TRIGGER {trigger}_delete AFTER DELETE ON {table} BEGIN {discard} END")


def summary(conn):
    row = conn.execute("""SELECT COALESCE(MAX(i.seq),0) AS through,
        COUNT(*) AS total, COUNT(*) FILTER (WHERE i.state='unread') AS unread,
        COUNT(*) FILTER (WHERE i.state='unread' AND (i.kind='notice' OR r.status='due')) AS badge
        FROM inbox_items i LEFT JOIN reminders r ON i.kind='calendar' AND r.id=i.item_id WHERE i.state!='cleared'""").fetchone()
    return dict(row)


def apply(store, action, key):
    def change(conn):
        state = "read" if action.action == "read" else "cleared"
        eligible = ("unread",) if state == "read" else ("unread", "read")
        placeholders = ",".join("?" for _ in eligible)
        changed = conn.execute(
            f"UPDATE inbox_items SET state=? WHERE seq<=? AND state IN ({placeholders})",
            (state, action.through, *eligible),
        ).rowcount
        return {"changed": changed, "saved": True}

    return store.operation(key, {"type": "inbox_bulk", **action.model_dump()}, change)
