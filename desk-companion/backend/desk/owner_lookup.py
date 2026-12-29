"""Owner-scoped read tools. Nothing here writes or approves a draft.

Search covers saved notes, tasks, calendar titles, and memory facts.
The plate is today's or this week's open work in the owner timezone.
The clock uses that same timezone and the runtime clock.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator

from .rank import rank_rows
from .schemas import StrictModel
from .store import DomainError


Source = Literal["notes", "tasks", "calendar", "memory"]
_SOURCES: tuple[Source, ...] = ("notes", "tasks", "calendar", "memory")
_LIMIT = 8


class OwnerSearch(StrictModel):
    query: str = Field(min_length=1, max_length=80)
    sources: list[Source] = Field(
        default_factory=lambda: list(_SOURCES), min_length=1, max_length=4
    )

    @field_validator("query")
    @classmethod
    def compact_query(cls, value: str) -> str:
        text = " ".join(value.split())
        if not text:
            raise ValueError("A search query is required")
        return text

    @field_validator("sources")
    @classmethod
    def unique_sources(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value):
            raise ValueError("Name each source once")
        return value


class PlateQuery(StrictModel):
    window: Literal["today", "week"]
    focus_minutes: int | None = Field(default=None, strict=True, ge=1, le=240)


class OwnerClockArgs(StrictModel):
    pass


def owner_clock(runtime) -> dict:
    return {"saved": False, **_public(_bounds(runtime))}


def plate_summary(runtime, arguments: dict, *, principal=None) -> dict:
    from .day_focus import select
    from .trip_planning.availability import remote_busy

    query = PlateQuery.model_validate(arguments)
    window = query.window
    bounds = _bounds(runtime)
    start, end = (
        (bounds["today_start"], bounds["today_end"])
        if window == "today"
        else (
            bounds["week_start_at"],
            bounds["week_end_at"],
        )
    )
    remote, state = (), "not_checked"
    if window == "today" and principal and principal.get("session"):
        # The existing grant lets us request only free/busy times. Never project
        # remote titles or turn a connection error into claimed free time.
        remote, state = remote_busy(runtime, principal, start, end)
        with runtime.store.connection() as db:
            runtime.personal_context.require_owner_transaction(db, principal)
            if runtime.store.settings(db)["timezone"] != bounds["timezone"]:
                raise DomainError("PROVIDER_CONTEXT_CHANGED", 409)
    with runtime.store.connection() as db:
        snapshot = runtime.store.snapshot(start, end, conn=db)
        tasks = _plate_tasks(runtime, start, end, db)
        if snapshot["settings"]["timezone"] != bounds["timezone"]:
            raise DomainError("PROVIDER_CONTEXT_CHANGED", 409)
    rows = [o for o in snapshot["occurrences"] if o.get("origin") != "sample"]
    occurrences = [
        {
            "id": item.get("id"),
            "title": item.get("title") or "",
            "start": item.get("start"),
            "end": item.get("end"),
            "redacted": bool(item.get("redacted")),
        }
        for item in rows[:12]
    ]
    priority = {}
    if window == "today" and not snapshot["settings"]["hide_private"]:
        bounds["only_now"] = query.focus_minutes is not None
        bounds["now"] = runtime.store.clock().astimezone(ZoneInfo(bounds["timezone"])).isoformat()
        priority["focus"] = select(bounds, tasks, rows, query.focus_minutes or 25, google=state, remote=remote)
        priority["focus"]["revision"] = snapshot["revision"]
    if principal and principal.get("session"):
        with runtime.store.connection() as db:
            runtime.personal_context.require_owner_transaction(db, principal)
    return {
        **priority,
        "saved": False,
        "window": window,
        "timezone": bounds["timezone"],
        "start": bounds["today"] if window == "today" else bounds["week_start"],
        "end": bounds["today"] if window == "today" else bounds["week_end"],
        "tasks": tasks[:12],
        "occurrences": occurrences,
    }


def owner_search(runtime, arguments: dict, *, allow_memory: bool = True) -> dict:
    parsed = OwnerSearch.model_validate(arguments)
    if "memory" in parsed.sources and not allow_memory:
        raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
    matches = []
    if "notes" in parsed.sources:
        matches.extend(_notes(runtime, parsed.query))
    if "tasks" in parsed.sources:
        matches.extend(_tasks(runtime, parsed.query))
    if "calendar" in parsed.sources:
        matches.extend(_calendar(runtime, parsed.query))
    if "memory" in parsed.sources:
        matches.extend(_memory(runtime, parsed.query))
    return {"saved": False, "query": parsed.query, "matches": matches}


def _bounds(runtime) -> dict:
    with runtime.store.connection() as conn:
        name = runtime.store.settings(conn)["timezone"]
    zone = ZoneInfo(name)
    now = runtime.store.clock().astimezone(zone)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week = today - timedelta(days=today.weekday())
    return {
        "timezone": name,
        "now": now.isoformat(timespec="seconds"),
        "today": today.date().isoformat(),
        "weekday": now.strftime("%A"),
        "week_start": week.date().isoformat(),
        "week_end": (week + timedelta(days=6)).date().isoformat(),
        "today_start": today,
        "today_end": today + timedelta(days=1),
        "week_start_at": week,
        "week_end_at": week + timedelta(days=7),
    }


def _public(bounds: dict) -> dict:
    return {
        key: bounds[key]
        for key in ("timezone", "now", "today", "weekday", "week_start", "week_end")
    }


def _snippet(value: str, limit: int = 80) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _notes(runtime, query: str) -> list[dict]:
    candidates = []
    with runtime.store.connection() as conn:
        rows = conn.execute("SELECT id, state, request, created_at FROM computer_jobs").fetchall()
    for row in rows:
        request = json.loads(row["request"])
        if request.get("action") != "save_note":
            continue
        title, content = request.get("title") or "", request.get("content") or ""
        candidates.append(
            {
                "id": row["id"],
                "time": row["created_at"] or "",
                "text": f"{title}\n{content}",
                "payload": {
                    "source": "notes",
                    "id": row["id"],
                    "state": row["state"],
                    "title": title,
                    "snippet": _snippet(content),
                },
            }
        )
    return rank_rows(query, candidates, limit=_LIMIT)


def _tasks(runtime, query: str) -> list[dict]:
    candidates = []
    for task in runtime.tasks.listing(include_closed=True)["tasks"]:
        if task.get("redacted"):
            continue
        candidates.append(
            {
                "id": task["id"],
                "time": task.get("updated_at") or "",
                "text": " ".join(
                    str(task.get(key) or "") for key in ("title", "next_step", "waiting_for")
                ),
                "payload": {
                    "source": "tasks",
                    "id": task["id"],
                    "title": task["title"],
                    "status": task["status"],
                    "due_local": task.get("due_local"),
                },
            }
        )
    return rank_rows(query, candidates, limit=_LIMIT)


def _calendar(runtime, query: str) -> list[dict]:
    bounds = _bounds(runtime)
    start = bounds["today_start"] - timedelta(days=14)
    end = bounds["today_end"] + timedelta(days=45)
    candidates = []
    for item in runtime.store.snapshot(start, end)["occurrences"]:
        if item.get("redacted"):
            continue
        candidates.append(
            {
                "id": item.get("id") or "",
                "time": item.get("start") or "",
                "text": " ".join(
                    str(item.get(key) or "") for key in ("title", "location", "notes")
                ),
                "payload": {
                    "source": "calendar",
                    "id": item.get("id"),
                    "title": item.get("title") or "",
                    "start": item.get("start"),
                    "end": item.get("end"),
                },
            }
        )
    return rank_rows(query, candidates, limit=_LIMIT)


def _memory(runtime, query: str) -> list[dict]:
    candidates = []
    for row in runtime.memory.listing()["memories"]:
        candidates.append(
            {
                "id": row["id"],
                "time": row.get("updated_at") or "",
                "text": row.get("body") or "",
                "payload": {
                    "source": "memory",
                    "id": row["id"],
                    "version": row["version"],
                    "snippet": _snippet(row["body"], 160),
                },
            }
        )
    return rank_rows(query, candidates, limit=_LIMIT)


def _plate_tasks(runtime, start: datetime, end: datetime, db) -> list[dict]:
    chosen = []
    for task in runtime.tasks.listing(include_samples=False, conn=db)["tasks"]:
        if task.get("paused"):
            continue
        due = task.get("due_at")
        undated = due is None
        in_window = False
        if due:
            due_at = datetime.fromisoformat(due.replace("Z", "+00:00")).astimezone(UTC)
            in_window = start.astimezone(UTC) <= due_at < end.astimezone(UTC)
        if not (in_window or task.get("overdue") or undated or task.get("followup")):
            continue
        steps = task.get("steps", [])
        step = next((s["title"] for s in steps if not s["done"]), "")
        written = task.get("next_step", "").strip()
        if not step and not any(s["title"].strip().casefold() == written.casefold() for s in steps):
            step = written
        chosen.append(
            {
                "id": task["id"],
                "title": "" if task.get("redacted") else task["title"],
                "due_at": due,
                "overdue": bool(task.get("overdue")),
                "undated": undated,
                "status": task["status"],
                "next_step": "" if task.get("redacted") else step,
                **({"checklist_done": True} if steps and not step and not task.get("redacted") else {}),
                "followup": bool(task.get("followup")),
                "waiting_for": "" if task.get("redacted") else task.get("waiting_for", ""),
                "redacted": bool(task.get("redacted")),
            }
        )
    return chosen
