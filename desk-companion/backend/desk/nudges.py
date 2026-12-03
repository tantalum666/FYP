"""Owner check-ins using the saved quiet hours and briefing preferences.

Morning briefing reuses ``daily_brief_enabled`` and ``daily_brief_time``.
The evening check-in is two more fields on that same preference record.
Task follow-ups stay in ``tasks.tick``. This module does not call a model.
"""

import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends

from .calendar import iso
from .notify import Notice
from .task_agenda import brief
from .store import DomainError, encode
from .workspace_data import is_quiet

OPEN = {"todo", "in_progress", "waiting"}
_NUDGE_ID = re.compile(r"(?:morning_brief|evening_check)-\d{4}-\d{2}-\d{2}")


def due_kinds(prefs: dict, now_local: datetime) -> list[str]:
    """One daily check-in after its saved time; late app openings can catch up."""
    if prefs.get("proactivity") == "off" or now_local.tzinfo is None or is_quiet(prefs, now_local):
        return []
    due = []
    for kind, flag, clock_key in (
        ("morning_brief", "daily_brief_enabled", "daily_brief_time"),
        ("evening_check", "evening_check_enabled", "evening_check_time"),
    ):
        if kind == "evening_check" and prefs.get("proactivity") == "low":
            continue
        clock = prefs.get(clock_key) or ""
        if not prefs.get(flag) or len(clock) != 5:
            continue
        start = now_local.replace(
            hour=int(clock[:2]), minute=int(clock[3:]), second=0, microsecond=0
        )
        elapsed = (now_local - start).total_seconds()
        # The durable date key still prevents replay. A morning brief does not
        # suddenly appear with the evening check-in after a whole day offline.
        end = prefs.get("evening_check_time", "21:00") if kind == "morning_brief" else "23:59"
        if end <= clock:
            end = "23:59"
        if elapsed >= 0 and now_local.strftime("%H:%M") < end:
            due.append(kind)
    return due


def explain(kind: str, when: str) -> dict[str, str]:
    """Why this check-in fired. The saved clock time is part of the sentence."""
    if kind == "morning_brief":
        return {
            "reason_en": (
                "Morning briefing is enabled and its saved local time "
                f"{when} has arrived, and quiet hours are not in effect."
            ),
            "reason_zh": (f"早晨简报已触发：已到保存的简报时间 {when}，且当前不在安静时段。"),
        }
    return {
        "reason_en": (
            "Evening check-in is enabled and its saved local time "
            f"{when} has arrived, and quiet hours are not in effect."
        ),
        "reason_zh": (f"晚间检查已触发：已到保存的检查时间 {when}，且当前不在安静时段。"),
    }


def _view(row) -> dict:
    import json

    return {
        "id": row["id"],
        "kind": row["kind"],
        "state": row["state"],
        "created_at": row["created_at"],
        **json.loads(row["content"]),
    }


class NudgeService:
    def __init__(self, runtime):
        self.runtime, self.store = runtime, runtime.store
        with self.store.connection(write=True) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS owner_nudges(
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    state TEXT NOT NULL,
                    content TEXT NOT NULL
                )"""
            )

    def tick(self) -> None:
        prefs = self.runtime.data.preferences()
        with self.store.connection() as conn:
            zone = ZoneInfo(self.store.settings(conn)["timezone"])
        now_local = self.store.clock().astimezone(zone)
        kinds = due_kinds(prefs, now_local)
        if not kinds:
            return
        day = now_local.date().isoformat()
        with self.store.connection() as conn:
            kinds = [
                kind
                for kind in kinds
                if not conn.execute(
                    "SELECT 1 FROM owner_nudges WHERE id=?", (f"{kind}-{day}",)
                ).fetchone()
            ]
        if not kinds:
            return
        pending = []
        with self.store.connection(write=True) as conn:
            wrote = False
            for kind in kinds:
                nudge_id = f"{kind}-{day}"
                if conn.execute("SELECT 1 FROM owner_nudges WHERE id=?", (nudge_id,)).fetchone():
                    continue
                when = prefs[
                    "daily_brief_time" if kind == "morning_brief" else "evening_check_time"
                ]
                content = {
                    **explain(kind, when),
                    **self._agenda(conn, now_local, kind)[0],
                }
                conn.execute(
                    "INSERT INTO owner_nudges VALUES(?,?,?,'open',?)",
                    (nudge_id, kind, iso(self.store.clock()), encode(content)),
                )
                self.store.record(conn, "nudge_opened", details={"kind": kind})
                title = (
                    ("Morning briefing", "早晨简报")
                    if kind == "morning_brief"
                    else ("Evening check-in", "晚间检查")
                )
                pending.append(
                    Notice(
                        nudge_id,
                        kind,
                        title[0],
                        title[1],
                        content["summary_en"],
                        content["summary_zh"],
                        content["reason_en"],
                        content["reason_zh"],
                    )
                )
                wrote = True
            if wrote:
                self.store.bump(conn)
        notifier = getattr(self.runtime, "notify", None)
        if notifier:
            for notice in pending:
                notifier.publish(notice, quiet=is_quiet(prefs, now_local))

    def _agenda(self, conn, now, kind):
        morning = kind == "morning_brief"
        events = 0
        if morning:
            start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            events = len(
                self.store.snapshot(start, start + timedelta(days=1), conn=conn)["occurrences"]
            )
        return brief(self.runtime.tasks.agenda_rows(conn), now, events, morning=morning)

    def inbox_notice(self, item):
        if (
            item.get("kind") not in {"morning_brief", "evening_check"}
            or item.get("state") != "open"
        ):
            return item
        with self.store.connection() as conn:
            now = self.store.clock().astimezone(ZoneInfo(self.store.settings(conn)["timezone"]))
        if item["id"] != f"{item['kind']}-{now.date()}":
            if "still followed up" in item.get("body_en", ""):
                return {
                    **item,
                    "body_zh": item["body_zh"].replace(
                        "仍在跟进的未完成事务", "当时已开启自动跟进的待办"
                    ),
                    "body_en": item["body_en"].replace(
                        "open task(s) still followed up",
                        "open task(s) with automatic follow-up enabled at the time",
                    ),
                }
            return item
        with self.store.connection() as conn:
            summary, upcoming = self._agenda(conn, now, item["kind"])
        # Preserve the delivered receipt. The owner's open brief can also show the live plan.
        return {
            **item,
            "current_agenda": {
                "body_en": summary["summary_en"],
                "body_zh": summary["summary_zh"],
                "as_of": iso(now),
                "next_task": {"id": upcoming["id"], "title": upcoming["title"]}
                if upcoming
                else None,
            },
        }

    def listing(self) -> dict:
        with self.store.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM owner_nudges ORDER BY created_at DESC, id LIMIT 14"
            ).fetchall()
        return {"nudges": [_view(row) for row in rows]}

    def dismiss(self, nudge_id: str, key: str) -> dict:
        if not _NUDGE_ID.fullmatch(nudge_id):
            raise DomainError("NUDGE_NOT_FOUND", 404)

        def apply(conn):
            row = conn.execute("SELECT * FROM owner_nudges WHERE id=?", (nudge_id,)).fetchone()
            if not row:
                raise DomainError("NUDGE_NOT_FOUND", 404)
            if row["state"] == "dismissed":
                return {"nudge": _view(row), "saved": True}
            conn.execute("UPDATE owner_nudges SET state='dismissed' WHERE id=?", (nudge_id,))
            if getattr(self.runtime, "notify", None) is not None:
                conn.execute("UPDATE notice_inbox SET state='dismissed' WHERE id=?", (nudge_id,))
            self.store.record(conn, "nudge_dismissed", details={"kind": row["kind"]})
            updated = conn.execute("SELECT * FROM owner_nudges WHERE id=?", (nudge_id,)).fetchone()
            return {"nudge": _view(updated), "saved": True}

        return self.store.operation(key, {"type": "nudge_dismiss", "id": nudge_id}, apply)


def nudge_routes(runtime, owner, operation_id):
    router = APIRouter(prefix="/api/nudges", dependencies=[Depends(owner)])

    @router.get("")
    def listing():
        return runtime.nudges.listing()

    @router.post("/{nudge_id}/dismissals")
    def dismiss(nudge_id: str, key=Depends(operation_id)):
        return runtime.nudges.dismiss(nudge_id, key)

    return router
