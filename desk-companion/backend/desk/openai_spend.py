"""Operator-provisioned FYP spending allocation. Amounts are integer micro-USD.

Each installation owns a fixed share of the fleet allowance. The native client
uses its server's ledger. Reads, cancellation and deletion remain available
when admission expires. A missing receipt retains its original reservation.
"""

from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import date, datetime, time, timedelta
import math
import os
from pathlib import Path
import sqlite3
import stat
from uuid import uuid4
from zoneinfo import ZoneInfo

from .bounded_json import bounded_json_post
from .openai_calendar_allowance import calendar_room, effective_rule
from .provider_policy import OPENAI_BROWSER_MODELS, OPENAI_TEXT_ENDPOINT
from .store import DomainError

HONG_KONG = ZoneInfo("Asia/Hong_Kong")
USD = 1_000_000
TEXT_STAGE = 80_000
TEXT_SESSION = 250_000
HOSTED_BROWSER = 2_000_000
VOICE = 2_500_000
_OWNER_TEST = ContextVar("desk_owner_test_spend", default=None)


def token_estimate(usage):
    if not isinstance(usage, dict):
        return None
    inp, out = usage.get("input_tokens"), usage.get("output_tokens")
    if type(inp) is not int or type(out) is not int or min(inp, out) < 0 or inp + out == 0:
        return None
    # Cached reads are a subset of input. Bound other inputs at the highest
    # cache-write rate because the turn does not itemize cache writes.
    details = usage.get("input_tokens_details")
    cached = details.get("cached_tokens") if isinstance(details, dict) else None
    if type(cached) is not int or not 0 <= cached <= inp:
        cached = 0
    input_rate, cache_rate, output_rate = (1100, 22, 1650) if inp > 272_000 else (550, 11, 1100)
    return ((inp - cached) * input_rate + cached * cache_rate + out * output_rate + 99) // 100


def voice_estimate(usage, elapsed, live=True):
    if live:
        backend = (
            token_estimate(
                {key: usage.get("backend_" + key) for key in ("input_tokens", "output_tokens")}
            )
            or 0
        )
        billed = usage.get("voice_seconds", 0)
        # Provider paused_seconds are already scaled at the standby rate.
        # Do not discount those units a second time or subtract them from
        # wall time. Use the higher of the receipt and local duration estimate.
        paused = min(elapsed, max(0, usage.get("voice_standby_wall_seconds", 0)))
        video = max(0, usage.get("voice_video_seconds", 0))
        duration = max(billed * 55_000, (elapsed - paused) * 55_000 + paused * 22_000)
        return backend + math.ceil((duration + video * 22_000) / 60)
    inp = usage.get("input_tokens", 0)
    out = usage.get("output_tokens", 0)
    return math.ceil((32 * inp + 64 * out) * 1.1)


def managed_estimate(result, connector):
    model = token_estimate(result.get("terminal_usage"))
    if model is None or not (result.get("turn_completed") and result.get("deletion_readback")):
        return None
    if connector:
        return model if result.get("environment") == "none" else None
    seconds = result.get("elapsed_seconds")
    if result.get("environment_size") != "small" or type(seconds) not in (float, int) or not 0 < seconds < 1200:
        return None
    # One 1 GB ($0.03 / 20 min) block for this short run, plus a block for
    # asynchronous hosted cleanup. This is a conservative estimate, not invoicing.
    return model + 60_000


def _secure(path):
    st = path.lstat()
    if (
        path.resolve() != path
        or not stat.S_ISREG(st.st_mode)
        or st.st_uid != os.getuid()
        or st.st_mode & 0o077
    ):
        raise ValueError("Invalid budget ledger path")


def provision(path, *, start, through, share, opening=0):
    """One-time installation. Repeating the same configuration never resets spending."""
    path = Path(path).absolute()
    if not (
        date.fromisoformat(start) <= date.fromisoformat(through)
        and type(share) is int
        and 0 < share <= 20 * USD
        and type(opening) is int
        and opening >= 0
    ):
        raise ValueError("Invalid approved allowance")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (
        path.parent.resolve() != path.parent
        or path.parent.stat().st_uid != os.getuid()
        or path.parent.stat().st_mode & 0o077
    ):
        raise ValueError("Use a private ledger directory")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
    except FileExistsError:
        pass
    _secure(path)
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS allowance(id INTEGER PRIMARY KEY CHECK(id=1),
                   starts TEXT,through TEXT,share INTEGER,opening INTEGER,latest_day TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS charges(id TEXT PRIMARY KEY,day TEXT NOT NULL,
                   kind TEXT NOT NULL,scope TEXT,held INTEGER NOT NULL,accounted INTEGER NOT NULL,
                   observed INTEGER NOT NULL DEFAULT 0, settled INTEGER NOT NULL DEFAULT 0)""")
        db.execute("CREATE INDEX IF NOT EXISTS charges_day ON charges(day)")
        db.execute("CREATE INDEX IF NOT EXISTS charges_scope ON charges(scope)")
        db.execute(
            "INSERT OR IGNORE INTO allowance VALUES(1,?,?,?,?,'')", (start, through, share, opening)
        )
        if db.execute("SELECT starts,through,share,opening FROM allowance").fetchone() != (
            start,
            through,
            share,
            opening,
        ):
            raise ValueError("Existing allowance differs; existing charges were preserved")
        db.execute(
            "INSERT OR IGNORE INTO charges VALUES('opening',?,'prior spending',NULL,?,?,?,1)",
            (start, opening, opening, opening),
        )


class DailySpend:
    def __init__(self, path, clock, *, owner_testing=False):
        self.path = Path(path).absolute() if path else None
        self.clock = clock
        self.owner_testing = bool(owner_testing and self.path)

    @property
    def owner_test_request(self):
        return self.owner_testing and _OWNER_TEST.get() is self

    @contextmanager
    def owner_request(self, authenticated):
        """Only host-authenticated, interactive work may use this desk's opt-in policy."""
        token = _OWNER_TEST.set(self if authenticated and self.owner_testing else None)
        try:
            yield
        finally:
            _OWNER_TEST.reset(token)

    @staticmethod
    def _test_attempt_count(db, ids):
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='owner_test_attempts'").fetchone():
            return 0
        params = ",".join("?" for _ in ids)
        return db.execute(f"SELECT COUNT(*) FROM owner_test_attempts WHERE charge_id IN ({params})", ids).fetchone()[0]

    @contextmanager
    def _db(self, write=False):
        try:
            _secure(self.path)
            with (
                closing(
                    sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=4)
                ) as db,
                db,
            ):
                db.row_factory = sqlite3.Row
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield db
        except (OSError, sqlite3.Error, ValueError) as error:
            raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503) from error

    def _period(self, db, *, record=False):
        now = self.clock().astimezone(HONG_KONG)
        day = now.date().isoformat()
        rule = effective_rule(db)
        if not rule:
            raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
        if record and day > rule["through"] and day > rule["latest_day"]:
            # A failed attempt after expiry must not reopen after a host clock rollback.
            db.execute("UPDATE allowance SET latest_day=? WHERE id=1", (day,))
            db.commit()
        if not rule["starts"] <= day <= rule["through"] or day < rule["latest_day"]:
            raise DomainError("OPENAI_BUDGET_PERIOD_CLOSED", 429)
        return now, day, rule

    def check_open(self):
        if self.path:
            with self._db(True) as db:
                self._period(db, record=True)

    def allocate_today(self, *, local, other_devices, margin, reason):
        """Record an operator's HK-day split of the existing US$20 fleet authorization."""
        if (any(type(v) is not int or v < 0 for v in (local, other_devices, margin))
                or local <= 0 or not reason.strip()):
            raise ValueError("The allocations and headroom must account for the authorized fleet total")
        with self._db() as db:
            approved = effective_rule(db)
        if (local + other_devices + margin !=
                (approved["share"] if "calendar" in approved.keys() else 20 * USD)):
            raise ValueError("The split must match this term's fleet authorization")
        with self._db(True) as db:
            _, day, rule = self._period(db, record=True)
            total = rule["share"] if "calendar" in rule.keys() else 20 * USD
            if local + other_devices + margin != total:
                raise DomainError("OPENAI_BUDGET_TERM_CONFLICT", 409)
            db.execute("CREATE TABLE IF NOT EXISTS daily_allocations("
                       "day TEXT PRIMARY KEY, local INTEGER, other_devices INTEGER, margin INTEGER, reason TEXT)")
            db.execute("INSERT OR IGNORE INTO daily_allocations VALUES(?,?,?,?,?)",
                       (day, local, other_devices, margin, reason))
            row = db.execute("SELECT local,other_devices,margin,reason FROM daily_allocations WHERE day=?", (day,)).fetchone()
            if tuple(row) != (local, other_devices, margin, reason):
                raise ValueError("A different allocation has already been recorded for this day")

    @staticmethod
    def _daily_share(db, day, default):
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='daily_allocations'").fetchone():
            row = db.execute("SELECT local FROM daily_allocations WHERE day=?", (day,)).fetchone()
            if row:
                return row[0]
        return default

    def reserve(self, ident, kind, amount, *, scope=None, seconds=60):
        if not self.path:
            return
        if type(amount) is not int or amount <= 0:
            raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
        with self._db(True) as db:
            now, day, rule = self._period(db, record=True)
            midnight = datetime.combine(now.date() + timedelta(days=1), time.min, HONG_KONG)
            testing = self.owner_test_request
            if (not testing or day == rule["through"]) and (midnight - now).total_seconds() <= seconds:
                raise DomainError("OPENAI_BUDGET_DAY_END", 429)
            prior = db.execute(
                "SELECT day,kind,scope,held FROM charges WHERE id=?", (ident,)
            ).fetchone()
            if prior:
                # Billing admission is not an idempotency grant to send again.
                raise DomainError("OPENAI_BUDGET_ATTEMPT_REUSED", 409)
            if not testing:
                amount = self._bounded_amount(db, day, rule, kind, amount, scope)
            db.execute(
                "INSERT INTO charges(id,day,kind,scope,held,accounted) VALUES(?,?,?,?,?,?)",
                (ident, day, kind, scope, amount, amount),
            )
            if testing:
                # Keep the prior estimate for unfinished accounting. Stamp the actual
                # attempt so late receipts can honor its admission mode after a restart.
                db.execute("CREATE TABLE IF NOT EXISTS owner_test_attempts("
                           "charge_id TEXT PRIMARY KEY REFERENCES charges(id))")
                db.execute("INSERT INTO owner_test_attempts VALUES(?)", (ident,))
            db.execute("UPDATE allowance SET latest_day=? WHERE id=1", (day,))

    def _bounded_amount(self, db, day, rule, kind, amount, scope):
        used = db.execute("SELECT COALESCE(SUM(accounted),0) FROM charges WHERE day=?", (day,)).fetchone()[0]
        share = self._daily_share(db, day, rule["share"])
        calendar = calendar_room(db, day, rule)
        if calendar:
            share = min(share, calendar["daily_limit"])
            used += calendar["day_opening"]
            if kind == "flight_mcp":
                amount = min(amount, calendar["remaining"])
            if amount > calendar["remaining"] or (kind == "flight_mcp" and amount < 2 * TEXT_STAGE):
                raise DomainError("OPENAI_MONTHLY_BUDGET_REACHED", 429)
        if kind == "flight_mcp":
            amount = min(amount, share - used)
            if amount < 2 * TEXT_STAGE:
                raise DomainError("OPENAI_DAILY_BUDGET_REACHED", 429)
        if used + amount > share:
            raise DomainError("OPENAI_DAILY_BUDGET_REACHED", 429)
        if scope:
            scoped = db.execute("SELECT COALESCE(SUM(accounted),0) FROM charges WHERE scope=?", (scope,)).fetchone()[0]
            if scoped + amount > TEXT_SESSION:
                raise DomainError("OPENAI_SESSION_BUDGET_REACHED", 429)
        return amount

    def active(self, ident):
        if not self.path:
            return
        with self._db() as db:
            _, day, _ = self._period(db)
            row = db.execute("SELECT day,settled FROM charges WHERE id=?", (ident,)).fetchone()
            if not row or row["settled"] or row["day"] > day:
                raise DomainError("OPENAI_BUDGET_PERIOD_CLOSED", 429)
            if row["day"] != day and not self._test_attempt_count(db, (ident,)):
                raise DomainError("OPENAI_BUDGET_PERIOD_CLOSED", 429)

    def usage(self, ids, amount, *, final=False, retain=False):
        """Only settle complete receipts. Repeated cumulative observations cannot create credit."""
        if not self.path or amount is None:
            return
        if type(amount) is not int or amount < 0:
            raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
        ids = tuple(dict.fromkeys(ids))
        params = ",".join("?" for _ in ids)
        if not ids:
            return
        stop = False
        with self._db(True) as db:
            rows = db.execute(f"SELECT * FROM charges WHERE id IN ({params})", ids).fetchall()
            if len(rows) != len(ids):
                raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
            test_count = self._test_attempt_count(db, ids)
            if test_count not in (0, len(rows)):
                raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
            if len(rows) > 1 and (rows[0]["scope"] is None or len({r["scope"] for r in rows}) != 1
                                  or (not test_count and len({r["day"] for r in rows}) != 1)):
                raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
            observed = max(amount, max(r["observed"] for r in rows))
            held = sum(r["held"] for r in rows)
            if final:
                if any(r["settled"] for r in rows) and not all(r["settled"] for r in rows):
                    raise DomainError("OPENAI_BUDGET_UNAVAILABLE", 503)
                accounted = max(observed, held) if retain else observed
                if all(r["settled"] for r in rows):
                    accounted = max(accounted, sum(r["accounted"] for r in rows))
                db.execute(f"UPDATE charges SET settled=1,accounted=0 WHERE id IN ({params})", ids)
                db.execute(
                    "UPDATE charges SET observed=?,accounted=? WHERE id=?",
                    (observed, accounted, ids[0]),
                )
            elif not any(r["settled"] for r in rows):
                db.execute(
                    "UPDATE charges SET observed=?,accounted=held+? WHERE id=?",
                    (observed, max(0, observed - held), ids[0]),
                )
                stop = not test_count and observed * 10 >= held * 9
        if stop:
            raise DomainError("OPENAI_BUDGET_EARLY_STOP", 429)

    def summary(self):
        from .openai_cost_statement import latest_statement
        if not self.path:
            return {"configured": False}
        day = self.clock().astimezone(HONG_KONG).date().isoformat()
        with self._db() as db:
            rule = effective_rule(db)
            share = self._daily_share(db, day, rule["share"])
            used = db.execute(
                "SELECT COALESCE(SUM(accounted),0) FROM charges WHERE day=?", (day,)
            ).fetchone()[0]
            amounts = db.execute(
                "SELECT COALESCE(SUM(CASE WHEN id='opening' THEN accounted ELSE 0 END),0),"
                "COALESCE(SUM(CASE WHEN id!='opening' THEN MIN(accounted,observed) ELSE 0 END),0)"
                " FROM charges WHERE day=?", (day,)
            ).fetchone()
            opening, estimate = amounts
            calendar = calendar_room(db, day, rule)
            active = rule["starts"] <= day <= rule["through"] and day >= rule["latest_day"]
            if calendar:
                share = min(share, calendar["daily_limit"])
                used += calendar["day_opening"]
                opening += calendar["day_opening"]
            available = max(0, share - used) if active else 0
            if calendar:
                available = min(available, calendar["remaining"])
            return {
                "configured": True,
                "owner_tests_uncapped": self.owner_testing,
                "day": day,
                "timezone": "Asia/Hong_Kong",
                "through": rule["through"],
                "active": rule["starts"] <= day <= rule["through"] and day >= rule["latest_day"],
                "allocated_usd": share / USD,
                "accounted_usd": used / USD,
                "local_budget_used_usd": used / USD,
                "observed_usage_estimate_usd": estimate / USD,
                "reserved_or_unpriced_usd": (used - opening - estimate) / USD,
                "opening_debit_usd": opening / USD,
                "last_platform_statement": latest_statement(db),
                "available_usd": available / USD,
                **({
                    "monthly_limit_usd": calendar["monthly_limit"] / USD,
                    "month_platform_opening_usd": calendar["month_opening"] / USD,
                    "month_local_accounted_usd": calendar["month_accounted"] / USD,
                    "prior_unpriced_reserve_usd": calendar["old_holds"] / USD,
                    "monthly_available_usd": calendar["remaining"] / USD if active else 0,
                } if calendar else {}),
            }

    def import_cost_statement(self, raw, scope):
        from .openai_cost_statement import save_statement

        with self._db(True) as db:
            return save_statement(db, raw, scope, self.clock())


def budgeted_response(client, endpoint, *, headers, json_body, budget=None):
    """Count the exact input before an eligible Responses generation, including file/image inputs."""
    if not budget or not budget.path:
        return bounded_json_post(client, endpoint, headers=headers, json_body=json_body)
    if (
        endpoint != OPENAI_TEXT_ENDPOINT
        or json_body.get("model") not in OPENAI_BROWSER_MODELS
        or json_body.get("store") is not False
        or json_body.get("stream")
        or type(json_body.get("max_output_tokens")) is not int
        or not 0 < json_body["max_output_tokens"] <= 1600
    ):
        raise DomainError("OPENAI_BUDGET_UNSUPPORTED_REQUEST", 409)
    # This read-only endpoint sees the same selected input and runs the same auth hooks.
    body = {
        k: json_body[k]
        for k in (
            "model",
            "input",
            "instructions",
            "reasoning",
            "text",
            "tools",
            "tool_choice",
            "parallel_tool_calls",
        )
        if k in json_body
    }
    budget.check_open()
    counted = bounded_json_post(client, endpoint + "/input_tokens", headers=headers, json_body=body)
    n = counted.get("input_tokens")
    if type(n) is not int or not 0 <= n <= 922_000:
        raise DomainError("OPENAI_BUDGET_TOKEN_COUNT", 409)
    maximum = token_estimate(
        {"input_tokens": math.ceil(n * 1.1) + 128, "output_tokens": json_body["max_output_tokens"]}
    )
    ident = uuid4().hex
    budget.reserve(ident, "responses", maximum)
    budget.active(ident)
    result = bounded_json_post(
        client, endpoint, headers=headers, json_body={**json_body, "service_tier": "default"}
    )
    budget.usage([ident], token_estimate(result.get("usage")), final=True)
    return result
