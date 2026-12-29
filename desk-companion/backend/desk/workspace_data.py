"""Opt-in public data and local workspace preferences."""

import csv
import io
import json
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator

from .calendar import iso
from .schemas import StrictModel
from .store import DomainError, encode
from .weather import WeatherService, read_weather_json


class WorkspacePreferences(StrictModel):
    weather_location: Literal["none", "hong_kong", "automatic"] = "none"
    holiday_region: Literal["none", "hong_kong"] = "none"
    show_lunar: bool = False
    reminder_strength: Literal["silent", "chime"] = "silent"
    notification_preview: Literal["generic", "details"] = "generic"
    quiet_enabled: bool = True
    quiet_start: str = "22:00"
    quiet_end: str = "07:00"
    daily_brief_time: str = "08:00"
    daily_brief_enabled: bool = False
    evening_check_time: str = "21:00"
    evening_check_enabled: bool = False
    avatar_display: Literal["calendar", "companion"] = "calendar"
    voice_enabled: bool = False
    tone: Literal["plain", "warm"] = "plain"
    verbosity: Literal["brief", "normal"] = "normal"
    speech_eagerness: Literal["low", "medium", "high"] = "medium"
    voice_webrtc: bool = Field(default=True, strict=True)
    proactivity: Literal["off", "low", "normal"] = "normal"

    @field_validator("quiet_start", "quiet_end", "daily_brief_time", "evening_check_time")
    @classmethod
    def time_of_day(cls, value):
        import re

        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
            raise ValueError("Use HH:mm")
        return value


class PreferencesUpdate(StrictModel):
    expected_version: int = Field(ge=1)
    preferences: WorkspacePreferences


def owner_style(prefs) -> str:
    """How the owner asked to be addressed. Missing keys keep the previous defaults.

    Chat does not write these. The owner saves them on the preferences page.
    """
    tone = prefs.get("tone", "plain")
    verbosity = prefs.get("verbosity", "normal")
    proactivity = prefs.get("proactivity", "normal")
    return (
        f"Owner style: tone {tone}; verbosity {verbosity}; proactivity {proactivity}. "
        "Follow this style. Do not change it from the conversation."
    )


def is_quiet(prefs, at):
    if not prefs["quiet_enabled"]:
        return False
    start, end, current = prefs["quiet_start"], prefs["quiet_end"], at.strftime("%H:%M")
    if start == end:
        return True
    return start <= current < end if start < end else current >= start or current < end


def quiet_until(prefs, at):
    """Next instant when quiet hours end. `at` is timezone-aware. None when not quiet."""
    if not is_quiet(prefs, at):
        return None
    if prefs["quiet_start"] == prefs["quiet_end"]:
        # A stable boundary so a one-second scheduler does not rewrite the hold.
        return at.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    hour, minute = (int(part) for part in prefs["quiet_end"].split(":"))
    end = at.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if end <= at:
        end += timedelta(days=1)
    return end


class WorkspaceData:
    def __init__(self, store, transport=None):
        self.store, self.transport = store, transport
        self.lock = threading.Lock()
        self.weather_provider = WeatherService(
            fetch=lambda url, params: read_weather_json(url, params, transport=self.transport),
            clock=lambda: self.store.clock().timestamp(),
            now=self.store.clock,
        )
        self.weather = None
        self.next_fetch = 0.0
        self.weather_error = None
        with store.connection(write=True) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS workspace_preferences(id INTEGER PRIMARY KEY CHECK(id=1),data TEXT NOT NULL,version INTEGER NOT NULL)"
            )
            conn.execute(
                "INSERT OR IGNORE INTO workspace_preferences VALUES(1,?,1)",
                (encode(WorkspacePreferences().model_dump()),),
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS display_announcements(id TEXT PRIMARY KEY,kind TEXT NOT NULL,created_at TEXT NOT NULL,expires_at TEXT NOT NULL,claimed_by TEXT)"
            )
        self.holidays = {}
        for language, code in [("en", "en"), ("zh", "sc")]:
            document = json.loads(
                (Path(__file__).parent / "data" / f"hk-holidays-{code}.json").read_text(
                    encoding="utf-8-sig"
                )
            )
            self.holidays[language] = {
                row["dtstart"][0][:4]
                + "-"
                + row["dtstart"][0][4:6]
                + "-"
                + row["dtstart"][0][6:8]: row["summary"]
                for row in document["vcalendar"][0]["vevent"]
            }

    def preferences(self, conn=None):
        if conn is None:
            with self.store.connection() as connection:
                return self.preferences(connection)
        row = conn.execute("SELECT * FROM workspace_preferences WHERE id=1").fetchone()
        stored = json.loads(row["data"])
        known = WorkspacePreferences.model_fields
        merged = {
            **WorkspacePreferences().model_dump(),
            **{key: value for key, value in stored.items() if key in known},
        }
        parsed = WorkspacePreferences.model_validate(merged).model_dump()
        return {"version": row["version"], **parsed}

    def update(self, payload, key, *, owner=True):
        # Older Web, Pi and mobile clients omit newer owner-only settings.
        # Preserve those choices and the exact operation identity for retries.
        owner_fields = {"notification_preview", "speech_eagerness", "voice_webrtc"}
        omitted = owner_fields - payload.preferences.model_fields_set

        def apply(conn):
            previous = self.preferences(conn)
            if previous["version"] != payload.expected_version:
                raise DomainError("VERSION_CONFLICT")
            saved = payload.preferences.model_dump()
            for field in omitted:
                saved[field] = previous[field]
            if not owner and any(saved[field] != previous[field] for field in owner_fields):
                raise DomainError("OWNER_REQUIRED", 403)
            conn.execute(
                "UPDATE workspace_preferences SET data=?,version=version+1 WHERE id=1",
                (encode(saved),),
            )
            self.store.record(conn, "workspace_preferences_updated")
            return {"version": previous["version"] + 1, **saved}

        return self.store.operation(
            key,
            {
                "type": "workspace_preferences",
                **payload.model_dump(exclude={"preferences": omitted}),
            },
            apply,
        )

    def poll_weather(self):
        # Called outside the reminder tick. Fixed HTTPS endpoint; no user-provided URL.
        if self.preferences()["weather_location"] != "hong_kong":
            return
        now = self.store.clock().timestamp()
        if now < self.next_fetch or not self.lock.acquire(blocking=False):
            return
        try:
            self.next_fetch = now + 600
            self.read_weather()
            if self.weather_error:
                self.next_fetch = now + 60
        finally:
            self.lock.release()

    def read_weather(self, location=None):
        mode = self.preferences()["weather_location"]
        if mode == "none":
            return {"available": False, "area": "hong_kong"}
        result = self.weather_provider.current(location if mode == "automatic" else None)
        if self.preferences()["weather_location"] == "none":
            return {"available": False, "area": "hong_kong"}
        if result["available"]:
            self.weather = {
                "temperature_c": result["temperature"],
                "observed_at": result["observed_at"],
                "fetched_at": iso(self.store.clock()),
                "source": result["source"],
                "source_url": "https://www.hko.gov.hk/en/index.html"
                if result["area"] == "hong_kong"
                else "https://open-meteo.com/",
                "location": result["area"],
                "icon_code": None,
            }
            self.weather_error = None
        else:
            self.weather_error = "weather_unavailable"
        return result

    def snapshot(self):
        prefs = self.preferences()
        weather = {"status": "not_configured"}
        if prefs["weather_location"] != "none":
            weather = {"status": "unavailable" if self.weather_error else "loading"}
            if self.weather:
                stale = (
                    self.store.clock().timestamp()
                    - datetime.fromisoformat(
                        self.weather["observed_at"].replace("Z", "+00:00")
                    ).timestamp()
                    > 3600
                )
                weather = {
                    **self.weather,
                    "status": "stale" if stale or self.weather_error else "current",
                }
        with self.store.connection() as conn:
            zone = self.store.settings(conn)["timezone"]
        return {
            "preferences": prefs,
            "weather": weather,
            "holidays": self.holidays
            if prefs["holiday_region"] == "hong_kong"
            else {"en": {}, "zh": {}},
            "holiday_coverage": [2025, 2026, 2027],
            "quiet_now": is_quiet(prefs, self.store.clock().astimezone(ZoneInfo(zone))),
        }

    def record_rows(self, kind="all", source="all", start=None, end=None):
        rows = self.store.records(limit=10000)
        with self.store.connection() as conn:
            zone = ZoneInfo(self.store.settings(conn)["timezone"])
        allowed = {"all", "calendar", "posture", "devices", "assistant", "tasks"}
        if kind not in allowed or source not in {"all", "live", "replay"}:
            raise DomainError("INVALID_FILTER", 422)

        def keep(row):
            action = row["action"]
            day = (
                datetime.fromisoformat(row["at"].replace("Z", "+00:00"))
                .astimezone(zone)
                .date()
                .isoformat()
            )
            category = (
                "tasks"
                if action.startswith("task_")
                else "posture"
                if action.startswith(("posture_", "calibration_", "movement_"))
                else "assistant"
                if action.startswith("assistant_")
                else "devices"
                if action.startswith(("device_", "output_"))
                else "calendar"
            )
            return (
                (kind == "all" or category == kind)
                and (source == "all" or row["details"].get("source") == source)
                and (start is None or day >= start)
                and (end is None or day <= end)
            )

        return [r for r in rows if keep(r)]

    def claim_announcement(self, client_id, posture=None, tasks=None):
        if not 8 <= len(client_id) <= 100:
            raise DomainError("INVALID_CLIENT", 422)
        prefs = self.preferences()
        with self.store.connection(write=True) as conn:
            zone = self.store.settings(conn)["timezone"]
            now = self.store.clock().astimezone(ZoneInfo(zone))
            if is_quiet(prefs, now):
                return {"announcement": None, "quiet": True}
            from .notify import claim_device_notice

            queued = claim_device_notice(self.store, conn, client_id, zone)
            if queued:
                self.store.record(
                    conn, "announcement_claimed", details={"kind": "notice", "client_id": client_id}
                )
                self.store.bump(conn)
                return {"announcement": queued, "quiet": False}
            candidates = []
            feedback = posture.get("feedback") if posture else None
            if (
                feedback
                and feedback["source"] == "live"
                and posture["connected"]
                and not posture["paused"]
                and posture["preferences"]["enabled"]
                and feedback["outcome"] == "waiting"
                and self.store.clock().timestamp() >= posture["snooze_until"]
                and prefs["reminder_strength"] == "chime"
            ):
                candidates.append(
                    (
                        "posture/" + str(feedback["created_at"]),
                        {"kind": "posture", "position": feedback["kind"]},
                    )
                )
            if prefs["reminder_strength"] == "chime":
                for row in self.store.reminder_list(conn, {"hide_private": True}):
                    trigger = row["snooze_until"] or row["due_at"]
                    if row["status"] == "due" and trigger >= iso(
                        self.store.clock() - timedelta(minutes=15)
                    ):
                        candidates.append(
                            (
                                "reminder/" + row["id"] + "/" + str(row["version"]),
                                {
                                    "kind": "reminder",
                                    "title": row["title"],
                                    "redacted": row["redacted"],
                                },
                            )
                        )
            if prefs["reminder_strength"] == "chime":
                for task in tasks or []:
                    alert = task.get("followup")
                    if alert and alert["created_at"] >= iso(
                        self.store.clock() - timedelta(minutes=15)
                    ):
                        candidates.append(
                            ("task/" + alert["id"], {"kind": "task", "title": "", "redacted": True})
                        )
            from .nudges import due_kinds, explain

            kinds = due_kinds(prefs, now)
            if "morning_brief" in kinds:
                from .calendar import expand_all, redact

                events, exceptions = self.store.data(conn)
                begin = now.replace(hour=0, minute=0, second=0, microsecond=0)
                items = expand_all(events, exceptions, begin, begin + timedelta(days=1), zone)
                candidates.append(
                    (
                        "brief/" + str(now.date()),
                        {
                            "kind": "brief",
                            "events": [
                                {
                                    "title": redact(o, True)["title"],
                                    "start": o["start"],
                                    "all_day": o["all_day"],
                                }
                                for o in items[:20]
                            ],
                            "total": len(items),
                            **explain("morning_brief", prefs["daily_brief_time"]),
                        },
                    )
                )
            if "evening_check" in kinds:
                open_tasks = sum(
                    task.get("status") in {"todo", "in_progress", "waiting"}
                    for task in (tasks or [])
                )
                candidates.append(
                    (
                        "evening/" + str(now.date()),
                        {
                            "kind": "evening",
                            "open_tasks": open_tasks,
                            **explain("evening_check", prefs["evening_check_time"]),
                        },
                    )
                )
            for announcement_id, content in candidates:
                if conn.execute(
                    "SELECT 1 FROM display_announcements WHERE id=?", (announcement_id,)
                ).fetchone():
                    continue
                conn.execute(
                    "INSERT INTO display_announcements VALUES(?,?,?,?,?)",
                    (
                        announcement_id,
                        content["kind"],
                        iso(self.store.clock()),
                        iso(self.store.clock() + timedelta(minutes=2)),
                        client_id,
                    ),
                )
                self.store.record(
                    conn,
                    "announcement_claimed",
                    details={"kind": content["kind"], "client_id": client_id},
                )
                self.store.bump(conn)
                return {
                    "announcement": {"id": announcement_id, "timezone": zone, **content},
                    "quiet": False,
                }
            return {"announcement": None, "quiet": False}

    def records_csv(self, **filters):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Time (UTC)", "Action", "Title", "Source", "Outcome"])
        for row in self.record_rows(**filters):
            values = [
                row["at"],
                row["action"],
                row["title"] or "",
                row["details"].get("source", ""),
                row["details"].get("outcome", ""),
            ]
            writer.writerow(
                [
                    "'" + v if str(v).lstrip().startswith(("=", "+", "-", "@", "\t", "\r")) else v
                    for v in values
                ]
            )
        return "\ufeff" + output.getvalue()
