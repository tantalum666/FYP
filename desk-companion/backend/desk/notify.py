"""Delivery channels for check-ins and reminders.

The owner still pulls history from the nudge list. This module is how a new
nudge is handed to an open page, a browser notification, and the device
surface. Quiet hours suppress every channel. The same notice id is delivered
once per channel. Web Push is sent only when a PushService is attached.
"""

from dataclasses import dataclass
from datetime import timedelta

from fastapi import APIRouter, Depends

from . import inbox_state
from .inbox_state import InboxAction
from .calendar import iso
from .notification_preview import new_message, notification_preview, web_envelope
from .store import DomainError, encode


@dataclass(frozen=True)
class Notice:
    """One proactive item. Titles are counts or kinds, not private task names."""

    id: str
    kind: str
    title_en: str
    title_zh: str
    body_en: str
    body_zh: str
    reason_en: str
    reason_zh: str
    task_id: str | None = None

    def payload(self) -> dict:
        data = {
            "id": self.id,
            "kind": self.kind,
            "title_en": self.title_en,
            "title_zh": self.title_zh,
            "body_en": self.body_en,
            "body_zh": self.body_zh,
            "reason_en": self.reason_en,
            "reason_zh": self.reason_zh,
            "push": push_payload(self),
        }
        if self.task_id:
            data["task_id"] = self.task_id
        return data


def push_payload(notice: Notice) -> dict:
    """JSON a Web Push sender could POST later. This desk does not send it."""
    return {
        "title": notice.title_en,
        "body": notice.body_en,
        "tag": notice.id,
        "data": {"reason_en": notice.reason_en, "reason_zh": notice.reason_zh},
    }


def device_key(notice: Notice) -> str:
    """Id the existing announcement claim already uses, so one event is spoken once."""
    if notice.kind == "morning_brief" and notice.id.startswith("morning_brief-"):
        return "brief/" + notice.id.removeprefix("morning_brief-")
    if notice.kind == "evening_check" and notice.id.startswith("evening_check-"):
        return "evening/" + notice.id.removeprefix("evening_check-")
    if notice.kind == "followup" and notice.id.startswith("followup-"):
        return "task/" + notice.id.removeprefix("followup-")
    return "notify/" + notice.id


class InAppChannel:
    """Inbox for a page that is open. The page reads it; this is not a poll of the model."""

    name = "in_app"

    def accept(self, notice: Notice, conn, at) -> None:
        conn.execute(
            "INSERT INTO notice_inbox(id, created_at, state, content) VALUES(?,?,'open',?)",
            (notice.id, iso(at), encode(notice.payload())),
        )


class BrowserChannel:
    """Stores the Web Push-shaped payload. The open page may show a Notification."""

    name = "browser"

    def accept(self, notice: Notice, conn, at) -> None:
        conn.execute(
            "INSERT INTO browser_notices(id, created_at, content) VALUES(?,?,?)",
            (notice.id, iso(at), encode(push_payload(notice))),
        )


class DeviceChannel:
    """Queues a device-surface announcement until the display claims it."""

    name = "device"

    def accept(self, notice: Notice, conn, at) -> bool:
        # A follow-up is already spoken by the task announcement claim.
        if notice.kind == "followup":
            return False
        # The owner notice cites the facts. The always-on display only says to open Memory.
        if notice.kind == "memory_morning":
            content = {
                "kind": "notice",
                "notice_kind": notice.kind,
                "reason_en": "Open Memory to read the morning check-in.",
                "reason_zh": "请打开记忆页查看早晨核对。",
                "body_en": "Open Memory to read the morning check-in.",
                "body_zh": "请打开记忆页查看早晨核对。",
            }
        else:
            content = {
                "kind": "notice",
                "notice_kind": notice.kind,
                "reason_en": notice.reason_en,
                "reason_zh": notice.reason_zh,
                "body_en": notice.body_en,
                "body_zh": notice.body_zh,
            }
        conn.execute(
            "INSERT INTO device_notices(id, canonical_id, created_at, expires_at, content) "
            "VALUES(?,?,?,?,?)",
            (
                notice.id,
                device_key(notice),
                iso(at),
                iso(at + timedelta(minutes=15)),
                encode(content),
            ),
        )
        return True


class Notifier:
    def __init__(self, store, channels=None, push=None, *, runtime=None):
        self.store = store
        self.runtime = runtime
        self.owner_projection = lambda notice: notice
        self.locked = None
        self.push = push
        self.channels = (
            channels
            if channels is not None
            else [
                InAppChannel(),
                BrowserChannel(),
                DeviceChannel(),
            ]
        )
        with self.store.connection(write=True) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS notice_deliveries(
                    notice_id TEXT NOT NULL,
                    channel TEXT NOT NULL,
                    delivered_at TEXT NOT NULL,
                    PRIMARY KEY (notice_id, channel)
                );
                CREATE TABLE IF NOT EXISTS notice_inbox(
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    state TEXT NOT NULL,
                    content TEXT NOT NULL,
                    source TEXT
                );
                CREATE TABLE IF NOT EXISTS browser_notices(
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS device_notices(
                    id TEXT PRIMARY KEY,
                    canonical_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    claimed_by TEXT,
                    content TEXT NOT NULL
                );
                """
            )
        with self.store.connection(write=True) as conn:
            if "source" not in {r["name"] for r in conn.execute("PRAGMA table_info(notice_inbox)")}:
                conn.execute("ALTER TABLE notice_inbox ADD COLUMN source TEXT")
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS notice_inbox_source ON notice_inbox(source) "
                "WHERE source IS NOT NULL"
            )
            inbox_state.install(conn,"notice")

    def preview(self, ident):
        return notification_preview(self.runtime, ident) if self.runtime else new_message(ident)

    @staticmethod
    def dismiss_pending(conn, notice_id):
        if notice_id:
            conn.execute("UPDATE notice_inbox SET state='dismissed' WHERE id=?", (notice_id,))
            conn.execute("DELETE FROM browser_notices WHERE id=?", (notice_id,))
            conn.execute("DELETE FROM device_notices WHERE id=?", (notice_id,))

    def publish(self, notice: Notice, *, quiet: bool, guard=None, on_inbox=None) -> list[dict]:
        """Deliver once per channel, or to none of them during quiet hours."""
        if quiet:
            return [{"channel": channel.name, "status": "quiet"} for channel in self.channels]
        with self.store.connection(write=True) as conn:
            if guard is not None and not guard(conn):
                return [
                    {"channel": channel.name, "status": "suppressed"} for channel in self.channels
                ]
            results = self.enqueue(conn, notice, on_inbox=on_inbox)
        self.after_commit(notice, results)
        return results

    def enqueue(self, conn, notice: Notice, *, on_inbox=None) -> list[dict]:
        """Write local channels into the caller's authorized transaction. No network I/O."""
        if not notice.id or len(notice.id) > 80:
            raise DomainError("NOTICE_ID_INVALID", 422)
        at = self.store.clock()
        results = []
        browser_delivered = False
        wrote = False
        for channel in self.channels:
            seen = conn.execute(
                "SELECT 1 FROM notice_deliveries WHERE notice_id=? AND channel=?",
                (notice.id, channel.name),
            ).fetchone()
            if seen:
                results.append({"channel": channel.name, "status": "duplicate"})
                continue
            if channel.accept(notice, conn, at) is False:
                results.append({"channel": channel.name, "status": "skipped"})
                continue
            conn.execute(
                "INSERT INTO notice_deliveries VALUES(?,?,?)",
                (notice.id, channel.name, iso(self.store.clock())),
            )
            results.append({"channel": channel.name, "status": "delivered"})
            wrote = True
            if channel.name == "browser":
                browser_delivered = True
        if on_inbox is not None and any(
            item["channel"] == "in_app" and item["status"] in {"delivered", "duplicate"}
            for item in results
        ):
            on_inbox(conn)
        if browser_delivered and self.locked:
            self.locked.enqueue(conn, notice, at)
        if wrote:
            self.store.bump(conn)
        return results

    def after_commit(self, notice: Notice, results: list[dict]) -> None:
        """Only an already committed delivery can reach the optional push transport."""
        browser_delivered = any(
            row["channel"] == "browser" and row["status"] == "delivered" for row in results
        )
        if (browser_delivered and not self.locked and self.push is not None
                and (preview := self.preview(notice.id)) and self.push.dispatch(web_envelope(notice.id, preview))):
            # A browser outbox entry is local. Record the separate push-service
            # acknowledgement only after at least one subscription accepted the payload.
            with self.store.connection(write=True) as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO notice_deliveries VALUES(?,?,?)",
                    (notice.id, "web_push_accepted", iso(self.store.clock())),
                )

    def _inbox_projection(self, item):
        item = self.owner_projection(item)
        return self.runtime.nudges.inbox_notice(item) if self.runtime else item

    def listing(self, *, open_only=False, before=None) -> dict:
        import json

        with self.store.connection() as conn:
            if open_only:
                scope = "n.source IS NULL AND n.state='open' AND i.state!='cleared'"
                source = "notice_inbox n JOIN inbox_items i ON i.kind='notice' AND n.id=i.item_id"
                total = conn.execute(f"SELECT count(*) FROM {source} WHERE {scope}").fetchone()[0]
                params = ()
                if before:
                    anchor = conn.execute(
                        "SELECT created_at,id FROM notice_inbox WHERE id=? AND source IS NULL", (before,)
                    ).fetchone()
                    if not anchor:
                        raise DomainError("NOTICE_NOT_FOUND", 404)
                    scope += " AND (n.created_at < ? OR (n.created_at = ? AND n.id > ?))"
                    params = (anchor["created_at"], anchor["created_at"], anchor["id"])
                rows = conn.execute(
                    f"SELECT n.*, i.state AS inbox_state FROM {source} WHERE {scope} ORDER BY n.created_at DESC,n.id LIMIT 21",
                    params,
                ).fetchall()
                return {
                    "total": total,
                    "bulk": inbox_state.summary(conn),
                    "next": rows[19]["id"] if len(rows) > 20 else None,
                    "notices": [
                        {**self._inbox_projection({**json.loads(row["content"]), "state": row["state"]}),
                         "created_at": row["created_at"], "read": row["inbox_state"]=="read"}
                        for row in rows[:20]
                    ],
                }
            rows = conn.execute(
                """SELECT n.*,i.state AS inbox_state FROM notice_inbox n LEFT JOIN inbox_items i ON i.kind='notice' AND i.item_id=n.id
                   WHERE n.source IS NULL AND COALESCE(i.state,'unread')!='cleared' ORDER BY n.created_at DESC,n.id LIMIT 20"""
            ).fetchall()
        return {
            "notices": [
                self._inbox_projection({**json.loads(row["content"]), "state": row["state"], "read":row["inbox_state"]=="read"})
                for row in rows
            ]
        }

    def dismiss(self, notice_id: str, key: str) -> dict:
        def apply(conn):
            import json

            row = conn.execute(
                "SELECT * FROM notice_inbox WHERE id=? AND source IS NULL", (notice_id,)
            ).fetchone()
            if not row:
                raise DomainError("NOTICE_NOT_FOUND", 404)
            content = json.loads(row["content"])
            changed = False
            if row["state"] != "dismissed":
                conn.execute(
                    "UPDATE notice_inbox SET state='dismissed' WHERE id=?", (notice_id,)
                )
                changed = True
            # Inbox Dismiss for an initiative notice must clear the bound finding(s),
            # matching Conversation Got it — otherwise the home cue returns.
            if content.get("kind") == "initiative":
                if conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='initiative_findings'"
                ).fetchone():
                    cleared = conn.execute(
                        """UPDATE initiative_findings
                        SET state='dismissed'
                        WHERE notice_id=? AND state IN ('pending','obsolete')""",
                        (notice_id,),
                    )
                    if cleared.rowcount:
                        changed = True
                conn.execute("DELETE FROM browser_notices WHERE id=?", (notice_id,))
                conn.execute("DELETE FROM device_notices WHERE id=?", (notice_id,))
            if changed:
                self.store.bump(conn)
            return {"notice": {**content, "state": "dismissed"}, "saved": True}

        result = self.store.operation(key, {"type": "notice_dismiss", "id": notice_id}, apply)
        return {**result, "notice": self.owner_projection(result["notice"])}


def claim_device_notice(store, conn, client_id: str, zone: str):
    """Hand the oldest unclaimed device notice to one display, if the table exists."""
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='device_notices'"
    ).fetchone():
        return None
    now = iso(store.clock())
    row = conn.execute(
        """SELECT d.* FROM device_notices d LEFT JOIN inbox_items i ON i.kind='notice' AND i.item_id=d.id
           WHERE d.claimed_by IS NULL AND d.expires_at>? AND COALESCE(i.state,'unread')='unread'
           ORDER BY d.created_at,d.id LIMIT 1""",
        (now,),
    ).fetchone()
    while row:
        taken = conn.execute(
            "SELECT 1 FROM display_announcements WHERE id=?", (row["canonical_id"],)
        ).fetchone()
        conn.execute(
            "UPDATE device_notices SET claimed_by=? WHERE id=? AND claimed_by IS NULL",
            (client_id, row["id"]),
        )
        if not taken:
            import json

            conn.execute(
                "INSERT INTO display_announcements VALUES(?,?,?,?,?)",
                (
                    row["canonical_id"],
                    "notice",
                    now,
                    row["expires_at"],
                    client_id,
                ),
            )
            content = json.loads(row["content"])
            return {"id": row["canonical_id"], "timezone": zone, **content}
        row = conn.execute(
            """SELECT d.* FROM device_notices d LEFT JOIN inbox_items i ON i.kind='notice' AND i.item_id=d.id
               WHERE d.claimed_by IS NULL AND d.expires_at>? AND COALESCE(i.state,'unread')='unread'
               ORDER BY d.created_at,d.id LIMIT 1""",
            (now,),
        ).fetchone()
    return None


def notice_routes(runtime, owner, operation_id):
    router = APIRouter(prefix="/api/notices", dependencies=[Depends(owner)])

    @router.get("")
    def listing(open_only: bool = False, before: str | None = None):
        return runtime.notify.listing(open_only=open_only, before=before)

    @router.post("/bulk")
    def bulk(payload: InboxAction, key=Depends(operation_id)):
        return inbox_state.apply(runtime.store,payload,key)

    @router.get("/{notice_id}/preview")
    def preview(notice_id: str):
        from fastapi.responses import JSONResponse
        return JSONResponse({"preview": runtime.notify.preview(notice_id)}, headers={"Cache-Control": "no-store"})

    @router.post("/{notice_id}/dismissals")
    def dismiss(notice_id: str, key=Depends(operation_id)):
        return runtime.notify.dismiss(notice_id, key)

    return router
