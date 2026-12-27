"""Lease one approved itinerary per tick of the desk's commerce worker."""

import json
from datetime import datetime, timedelta
from uuid import uuid4

from ..calendar import iso
from ..notify import Notice
from ..store import DomainError, encode
from ..tasks import OPEN
from ..trip_planning.availability import local_spans
from ..trip_planning.comparison import compare
from .agenda import Missing
from .travel import exact_quote, protected_calendar

CHECK_EVERY = 30 * 60
EXTENDED_INTERVAL = 3 * 60 * 60
EXTENDED_LIMIT = timedelta(days=7)
RETRY_AFTER = 10 * 60


def initialize(db):
    # The task and event tables own checklist state and the calendar.
    # Restoring ordinary task backups never restores a remote access grant.
    db.executescript("""
        CREATE TABLE IF NOT EXISTS personal_arrangements(
            id TEXT PRIMARY KEY, task_id TEXT UNIQUE NOT NULL, parent TEXT, kind TEXT NOT NULL,
            events TEXT NOT NULL, brief TEXT NOT NULL, created TEXT NOT NULL,
            owner TEXT, chat TEXT, epoch INTEGER, settings INTEGER, proactive INTEGER,
            expires REAL, next_check REAL, lease TEXT, lease_until REAL,
            checked TEXT, result TEXT, notice TEXT, signals TEXT DEFAULT '[]');
        CREATE INDEX IF NOT EXISTS personal_due ON personal_arrangements(next_check);
        CREATE TABLE IF NOT EXISTS personal_trip_grants(
            plan_id TEXT PRIMARY KEY REFERENCES personal_arrangements(id) ON DELETE CASCADE,
            approved TEXT NOT NULL, until_at TEXT NOT NULL);
    """)


def session_until(runtime, db, owner, spec):
    session = db.execute("SELECT expires FROM sessions WHERE token_hash=?", (owner,)).fetchone()
    if not session:
        raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
    return min(datetime.fromisoformat(session[0]), datetime.fromisoformat(spec["start"]))


def extended_until(started, spec):
    return min(started + EXTENDED_LIMIT, datetime.fromisoformat(spec["start"]))


def is_standing(db, ident):
    return bool(
        db.execute("SELECT 1 FROM personal_trip_grants WHERE plan_id=?", (ident,)).fetchone()
    )


def enable(runtime, db, ident, spec, scope, *, extended=False, cutoff=None):
    prefs = runtime.data.preferences(db)
    until = session_until(runtime, db, scope.owner, spec)
    now = runtime.store.clock()
    if extended:
        # Only use the end shown when the review opened. A late click cannot
        # silently lengthen the user's agreement. No session cookie is retained.
        if not cutoff or cutoff > extended_until(now, spec):
            raise DomainError("PLAN_WATCH_SCOPE_CHANGED", 409)
        until = cutoff
    if (
        prefs["proactivity"] == "off"
        or until <= now
        or spec["zone"] != scope.timezone
        or spec["google_version"] != scope.google_version
    ):
        raise DomainError("PLAN_WATCH_SCOPE_CHANGED", 409)
    if (
        db.execute(
            """SELECT COUNT(*) FROM personal_arrangements
                    WHERE expires>? AND next_check IS NOT NULL AND id<>?""",
            (now.timestamp(), ident),
        ).fetchone()[0]
        >= 3
    ):
        raise DomainError("PLAN_WATCH_LIMIT", 409)
    if extended:
        db.execute("INSERT INTO personal_trip_grants VALUES(?,?,?)", (ident, iso(now), iso(until)))
    db.execute(
        """UPDATE personal_arrangements SET owner=?,chat=?,epoch=?,settings=?,proactive=?,
               expires=?,next_check=?,lease=NULL,lease_until=NULL,result=NULL,checked=NULL,signals='[]'
               WHERE id=?""",
        (
            scope.owner,
            scope.chat_id,
            scope.history_epoch,
            scope.settings_version,
            prefs["version"],
            until.timestamp(),
            now.timestamp() + (EXTENDED_INTERVAL if extended else CHECK_EVERY),
            ident,
        ),
    )


def stop(runtime, db, row):
    runtime.notify.dismiss_pending(db, row["notice"])
    db.execute("DELETE FROM personal_trip_grants WHERE plan_id=?", (row["id"],))
    db.execute(
        """UPDATE personal_arrangements SET owner=NULL,chat=NULL,epoch=NULL,settings=NULL,
                proactive=NULL,expires=NULL,next_check=NULL,lease=NULL,lease_until=NULL,notice=NULL
                WHERE id=?""",
        (row["id"],),
    )


def signed_out(runtime, db, owner):
    # A deliberate sign-out revokes the extension even if a different device
    # originally approved it. Only passive session expiry can cross a login.
    for row in db.execute(
        """SELECT * FROM personal_arrangements WHERE owner=? OR
                          id IN (SELECT plan_id FROM personal_trip_grants)""",
        (owner,),
    ).fetchall():
        stop(runtime, db, row)


def authorized(runtime, db, row):
    if not row or row["next_check"] is None:
        return False
    stamp = runtime.store.clock()
    store = runtime.store
    settings = store.settings(db)
    prefs = runtime.data.preferences(db)
    if (
        row["expires"] <= stamp.timestamp()
        or row["epoch"] != runtime.home_history._state(db)["epoch"]
        or settings["hide_private"]
        or row["settings"] != settings["version"]
        or row["proactive"] != prefs["version"]
        or prefs["proactivity"] == "off"
    ):
        return False
    if (
        not db.execute(
            "SELECT 1 FROM sessions WHERE token_hash=? AND expires>?", (row["owner"], iso(stamp))
        ).fetchone()
        and not db.execute(
            "SELECT 1 FROM personal_trip_grants WHERE plan_id=? AND until_at>?",
            (row["id"], iso(stamp)),
        ).fetchone()
    ):
        return False
    for task_id in (row["task_id"], row["parent"]):
        if task_id:
            task = db.execute("SELECT status,paused FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not task or task["status"] not in OPEN or task["paused"]:
                return False
    for event in json.loads(row["events"]):
        if not db.execute(
            "SELECT 1 FROM events WHERE id=? AND version=1 AND deleted=0", (event,)
        ).fetchone():
            return False
    spec = json.loads(row["brief"])
    return spec["google_version"] == runtime.google.account(db).get("version")


def _result(runtime, spec, guard):
    start, end = datetime.fromisoformat(spec["start"]), datetime.fromisoformat(spec["end"])
    busy = protected_calendar(runtime, spec, guard)
    if busy.overlaps(start, end):
        return {"state": "conflict"}
    query, windows, batches = exact_quote(runtime, spec, guard)
    options, _ = compare(batches, query, busy, runtime.store.clock())
    if not options:
        return {"state": "changed"}
    offer = options[0][0]
    current = offer.total
    return {
        "state": "lower" if current < spec["initial"] and current <= spec["target"] else "checked",
        "total_minor": current,
        "stay_minor": offer.hotel["amount_minor"],
        "air_minor": offer.fare["total_minor"],
    }


def _notify(runtime, ident, notice_id, state):
    def approved(db):
        item = db.execute(
            "SELECT * FROM personal_arrangements WHERE id=? AND notice=?", (ident, notice_id)
        ).fetchone()
        return authorized(runtime, db, item) and not runtime.price_watches._allowed(db)[1]

    titles = {
        "lower": ("Your trip estimate dropped", "原行程的机酒估价降了"),
        "conflict": ("New calendar conflict", "行程出现日历冲突"),
        "changed": ("Itinerary needs review", "原机酒组合需要重新核实"),
        "unverified": ("Unable to verify the trip", "暂时无法核实行程"),
        "clear": ("Calendar conflict cleared", "行程的日历冲突已解除"),
    }
    en, cn = titles[state]
    notice = Notice(
        notice_id,
        "personal_trip",
        en,
        cn,
        "Ask Alice for your saved plans to see what changed.",
        "问 Alice「我的安排」查看变化。",
        "No reservation or purchase was made.",
        "没有自动预订或付款。",
    )
    runtime.notify.publish(notice, quiet=False, guard=approved)


def advance(runtime, ident=None, *, principal=None, parent=None):
    store = runtime.store
    now = store.clock().timestamp()
    automatic = ident is None
    if automatic:
        with store.connection() as db:
            if not db.execute(
                """SELECT 1 FROM personal_arrangements WHERE next_check IS NOT NULL
                       AND (next_check<=? OR expires<=?)""",
                (now, now),
            ).fetchone():
                return
    with store.connection(write=True) as db:
        if automatic:
            row = db.execute(
                """SELECT * FROM personal_arrangements WHERE next_check IS NOT NULL
                 AND (next_check<=? OR expires<=?) AND (lease_until IS NULL OR lease_until<=?)
                 ORDER BY next_check LIMIT 1""",
                (now, now, now),
            ).fetchone()
            if not row:
                return
        else:
            runtime.personal_context.require_owner_transaction(db, principal)
            row = db.execute(
                "SELECT * FROM personal_arrangements WHERE id=? AND parent IS ?", (ident, parent)
            ).fetchone()
            if not row:
                raise DomainError("PLAN_NOT_FOUND", 404)
            if row["lease_until"] and row["lease_until"] > now:
                raise DomainError("PLAN_CHECKING", 409)
        ident = row["id"]
        if not authorized(runtime, db, row):
            if not automatic:
                raise DomainError("PLAN_WATCH_SCOPE_CHANGED", 409)
            stop(runtime, db, row)
            return
        if automatic and runtime.price_watches._allowed(db)[1]:
            db.execute(
                "UPDATE personal_arrangements SET next_check=? WHERE id=?", (now + 60, ident)
            )
            return
        lease = uuid4().hex
        db.execute(
            "UPDATE personal_arrangements SET lease=?,lease_until=? WHERE id=?",
            (lease, now + 120, ident),
        )
        spec = json.loads(row["brief"])

    def guard(db=None):
        if db is None:
            with store.connection() as conn:
                return guard(conn)
        item = db.execute(
            "SELECT * FROM personal_arrangements WHERE id=? AND lease=? AND lease_until>?",
            (ident, lease, store.clock().timestamp()),
        ).fetchone()
        if not authorized(runtime, db, item):
            raise DomainError("PLAN_WATCH_SCOPE_CHANGED", 409)
        if not automatic:
            runtime.personal_context.require_owner_transaction(db, principal)
        return item

    try:
        result = _result(runtime, spec, guard)
    except (Missing, DomainError, KeyError, ValueError, OSError, TypeError):
        result = {"state": "unverified"}
    notice_id = None
    with store.connection(write=True) as db:
        try:
            current = guard(db)
        except DomainError:
            if automatic:
                return
            raise
        begin, end = datetime.fromisoformat(spec["start"]), datetime.fromisoformat(spec["end"])
        if any(a < end and b > begin for a, b in local_spans(runtime, begin, end, db)):
            result = {"state": "conflict"}
        state = result["state"]
        old = json.loads(current["signals"])
        # A transition is delivered once. A provider error never clears a conflict.
        signals = [state] if state != "checked" else []
        if state == "unverified" and "conflict" in old:
            signals.append("conflict")
        change = state if state != "checked" else "clear" if "conflict" in old else None
        enabled, quiet = runtime.price_watches._allowed(db)
        stamp = store.clock()
        if change and change not in old and enabled and not quiet:
            notice_id = "trip-" + uuid4().hex
            runtime.notify.dismiss_pending(db, current["notice"])
        elif current["notice"] and not quiet and old != signals:
            runtime.notify.dismiss_pending(db, current["notice"])
            db.execute("UPDATE personal_arrangements SET notice=NULL WHERE id=?", (ident,))
        retry = (
            EXTENDED_INTERVAL
            if is_standing(db, ident)
            else RETRY_AFTER
            if state == "unverified"
            else CHECK_EVERY
        )
        db.execute(
            """UPDATE personal_arrangements SET checked=?,result=?,signals=?,lease=NULL,
                    lease_until=NULL,next_check=?,notice=COALESCE(?,notice) WHERE id=?""",
            (
                iso(stamp),
                encode(result),
                encode(old if quiet else signals),
                stamp.timestamp() + (60 if quiet else retry),
                notice_id,
                ident,
            ),
        )
        store.bump(db)
    if notice_id:
        _notify(runtime, ident, notice_id, change)
