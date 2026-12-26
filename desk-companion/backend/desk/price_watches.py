"""Owner-approved price checks on baskets, trips and Shopify search criteria."""

from datetime import datetime, timedelta, UTC
import json
import re
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import Field
from typing import Literal

from . import price_watch_sources as sources
from . import catalog_alerts, hotel_alerts
from .hkd import single_hkd_amount
from .calendar import iso
from .conversation import Conversations
from .notify import Notice
from .purchase_history import owner_scope
from .schemas import StrictModel
from .store import DomainError
from .tasks import OPEN
from .workspace_data import is_quiet


ACTIVE = ("watching", "ready", "matched")
QUOTE_TABLES = {**sources.TABLES, "hotel": "sandbox_hotel_checkouts"}
ID = r"^[a-f0-9]{32}$"


class WatchRequest(StrictModel):
    kind: Literal["shop", "air", "catalog", "hotel"]
    source_id: str = Field(pattern=ID)
    source_version: int | None = Field(default=None, ge=1, strict=True)
    task_id: str | None = Field(default=None, max_length=128)
    ceiling_minor: int = Field(strict=True, gt=0, le=10**9)
    interval_minutes: Literal[5, 15, 30, 60] = 15
    hours: int = Field(default=4, strict=True, ge=1, le=24)


class WatchScope(StrictModel):
    task_id: str | None = Field(default=None, max_length=128)


def public(row):
    return {
        "id": row["id"],
        "kind": row["kind"],
        "source_id": row["source_id"],
        "label": row["label"],
        "ceiling_minor": row["ceiling"],
        "currency": "HKD",
        "interval_minutes": row["cadence"],
        "state": row["state"],
        "expires": iso(datetime.fromtimestamp(row["expires"], UTC)),
        "checked_at": iso(datetime.fromtimestamp(row["checked"], UTC)) if row["checked"] else None,
        "last_minor": row["last_minor"],
        "reason": row["reason"],
        "armed": bool(row["armed"]),
        "checking": bool(row["lease"]),
    }


class PriceWatches:
    def __init__(self, runtime):
        self.runtime, self.store = runtime, runtime.store
        with self.store.connection(write=True) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS commerce_price_watches(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, chat TEXT NOT NULL, task TEXT, epoch INTEGER NOT NULL,
                kind TEXT NOT NULL, source_id TEXT NOT NULL, binding TEXT NOT NULL, label TEXT NOT NULL,
                ceiling INTEGER NOT NULL,cadence INTEGER NOT NULL,expires REAL NOT NULL,state TEXT NOT NULL,
                armed INTEGER NOT NULL,last_minor INTEGER,checked REAL,reason TEXT, next_check REAL NOT NULL,
                lease TEXT,lease_until REAL,created REAL NOT NULL)""")
            db.execute(
                "CREATE INDEX IF NOT EXISTS price_watches_due ON commerce_price_watches(state,next_check)"
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS price_watches_owner ON commerce_price_watches(owner,task,created)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS commerce_price_watch_reviews(
                watch_id TEXT NOT NULL REFERENCES commerce_price_watches(id) ON DELETE CASCADE,
                review_id TEXT NOT NULL, PRIMARY KEY(watch_id,review_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS commerce_watched_purchase_claims(
                kind TEXT NOT NULL, source_id TEXT NOT NULL, review_id TEXT NOT NULL,
                PRIMARY KEY(kind,source_id))""")
            for kind, table in sources.TABLES.items():
                db.execute(
                    f"CREATE INDEX IF NOT EXISTS watched_{kind}_source ON {table}(json_extract(data,'$.price_watch_origin'))"
                )
                legacy = db.execute(
                    f"""SELECT o.id,w.source_id FROM commerce_price_watch_reviews r
                    JOIN commerce_price_watches w ON w.id=r.watch_id AND w.kind=?
                    JOIN {table} o ON o.id=r.review_id AND o.owner=w.owner
                    WHERE json_type(o.data,'$.price_watch_origin') IS NULL""",
                    (kind,),
                ).fetchall()
                for old in legacy:
                    db.execute(
                        f"UPDATE {table} SET data=json_set(data,'$.price_watch_origin',?),serial=serial+1 WHERE id=?",
                        (old["source_id"], old["id"]),
                    )

    @staticmethod
    def claim_purchase(db, kind, order, *, read_only=False):
        """All of the original's price checks share one admission before money dispatch."""
        ident = order["id"]
        legacy = db.execute(
            """SELECT w.source_id FROM commerce_price_watches w
            JOIN commerce_price_watch_reviews r ON r.watch_id=w.id
            WHERE w.kind=? AND r.review_id=? LIMIT 1""",
            (kind, ident),
        ).fetchone()
        origin = order.get("price_watch_origin") or (legacy[0] if legacy else ident)
        winner = db.execute(
            "SELECT review_id FROM commerce_watched_purchase_claims WHERE kind=? AND source_id=?",
            (kind, origin),
        ).fetchone()
        if winner:
            if winner[0] != ident:
                raise DomainError("PRICE_WATCH_PURCHASE_STARTED", 409)
            return
        if (
            origin == ident
            and not db.execute(
                "SELECT 1 FROM commerce_price_watches WHERE kind=? AND source_id=? LIMIT 1",
                (kind, origin),
            ).fetchone()
        ):
            # A stopped/expired watch can leave a still-open quote in another tab.
            if not db.execute(
                f"SELECT 1 FROM {sources.TABLES[kind]} WHERE json_extract(data,'$.price_watch_origin')=? LIMIT 1",
                (origin,),
            ).fetchone():
                return
        approval = "$.approved" if kind == "shop" else "$.approved_minor"
        already = db.execute(
            f"""SELECT 1 FROM {sources.TABLES[kind]} WHERE id<>? AND
             (id=? OR json_extract(data,'$.price_watch_origin')=? OR id IN
              (SELECT r.review_id FROM commerce_price_watch_reviews r JOIN commerce_price_watches w ON r.watch_id=w.id
               WHERE w.kind=? AND w.source_id=?)) AND json_type(data,?)='integer' LIMIT 1""",
            (ident, origin, origin, kind, origin, approval),
        ).fetchone()
        if already:
            raise DomainError("PRICE_WATCH_PURCHASE_STARTED", 409)
        if not read_only:
            db.execute(
                "INSERT INTO commerce_watched_purchase_claims VALUES(?,?,?)", (kind, origin, ident)
            )

    @staticmethod
    def _purchase_state(db, watch):
        if watch["kind"] == "catalog":
            # A search is not a purchase or a mandate for a particular seller.
            return None
        if watch["kind"] == "hotel":
            hit = db.execute("SELECT data FROM sandbox_hotel_checkouts WHERE id=? AND owner=? AND chat=?",
                             (watch["source_id"], watch["owner"], watch["chat"])).fetchone()
            room = json.loads(hit[0]) if hit else {}
            if room.get("approved") is None:
                return None
            receipt = room.get("receipt") or {}
            return ("purchased" if receipt.get("paid") and receipt.get("booking_id")
                    else "purchase_started")
        table = sources.TABLES[watch["kind"]]
        source = db.execute(
            f"SELECT COALESCE(json_extract(data,'$.price_watch_origin'),id) FROM {table} WHERE id=? AND owner=?",
            (watch["source_id"], watch["owner"]),
        ).fetchone()
        origin = source[0] if source else watch["source_id"]
        rows = db.execute(
            f"""SELECT data FROM {table} WHERE owner=? AND chat<>'' AND json_extract(data,'$.task_id') IS ?
            AND (id IN (?,?) OR json_extract(data,'$.price_watch_origin')=? OR
                 id IN (SELECT review_id FROM commerce_price_watch_reviews WHERE watch_id=?))""",
            (watch["owner"], watch["task"], watch["source_id"], origin, origin, watch["id"]),
        )
        status = None
        for item in rows:
            order = json.loads(item["data"])
            approved = order.get("approved" if watch["kind"] == "shop" else "approved_minor")
            if type(approved) is not int or approved <= 0:
                continue
            receipt = order.get("receipt") or {}
            if (
                receipt.get("charged_minor") == approved
                and not receipt.get("last_verified")
                and (
                    watch["kind"] == "shop"
                    and receipt.get("order")
                    or watch["kind"] == "air"
                    and receipt.get("ticket_numbers")
                )
            ):
                return "purchased"
            status = "purchase_started"
        return status

    def _source(self, db, kind, ident, owner, task):
        if task and self.runtime.tasks.get(db, task)["status"] not in OPEN:
            raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
        table = QUOTE_TABLES[kind]
        hit = db.execute(
            f"SELECT chat,data FROM {table} WHERE id=? AND owner=? AND chat<>'' AND json_extract(data,'$.task_id') IS ?",
            (ident, owner, task),
        ).fetchone()
        if not hit:
            raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
        try:
            original = json.loads(hit["data"])
            spec = (hotel_alerts.describe(self.runtime, original) if kind == "hotel"
                    else sources.describe(self.runtime, kind, original))
            return hit["chat"], original, spec
        except (KeyError, ValueError, TypeError, IndexError):
            raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409) from None

    def _authorized(self, db, row):
        stamp = self.store.clock()
        now = stamp.timestamp()
        epoch = db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]
        if row["expires"] <= now:
            raise DomainError("PRICE_WATCH_EXPIRED", 410)
        if (
            row["epoch"] != epoch
            or self.store.settings(db)["hide_private"]
            or not db.execute(
                "SELECT 1 FROM sessions WHERE token_hash=? AND expires>?",
                (row["owner"], iso(stamp)),
            ).fetchone()
        ):
            raise DomainError("PRICE_WATCH_SCOPE_CHANGED", 409)
        if self._purchase_state(db, row):
            raise DomainError("PRICE_WATCH_PURCHASE_STARTED", 409)
        if row["kind"] == "catalog":
            if row["task"] and self.runtime.tasks.get(db, row["task"])["status"] not in OPEN:
                raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
            return catalog_alerts.criteria(row)
        chat, original, spec = self._source(
            db, row["kind"], row["source_id"], row["owner"], row["task"]
        )
        if chat != row["chat"] or spec["binding"] != row["binding"]:
            raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
        return original

    def _own(self, db, principal, task, ident):
        who = owner_scope(self.runtime, principal, task)
        self.runtime.personal_context.require_owner_transaction(db, principal)
        row = db.execute(
            "SELECT * FROM commerce_price_watches WHERE id=? AND owner=? AND task IS ?",
            (ident, who, task),
        ).fetchone()
        if not row:
            raise DomainError("PRICE_WATCH_NOT_FOUND", 404)
        return dict(row)

    def listing(self, principal, task=None, *, include_sources=True):
        who = owner_scope(self.runtime, principal, task)
        candidates = catalog_alerts.candidates(self.runtime, who, task) if include_sources else {}
        now = self.store.clock().timestamp()
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            epoch = db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]
            rows = db.execute(
                """SELECT * FROM commerce_price_watches WHERE owner=? AND task IS ? AND epoch=?
                               AND expires>? AND state IN ('watching','ready','matched','changed')
                               ORDER BY state='changed',created DESC LIMIT 12""",
                (who, task, epoch, now),
            ).fetchall()
            choices = []
            for kind, table in (QUOTE_TABLES.items() if include_sources else ()):
                for r in db.execute(
                    f"""SELECT id,data FROM {table} WHERE owner=? AND chat<>'' AND json_extract(data,'$.task_id') IS ?
                                   ORDER BY rowid DESC LIMIT 12""",
                    (who, task),
                ):
                    try:
                        record = json.loads(r["data"])
                        spec = (hotel_alerts.describe(self.runtime, record) if kind == "hotel"
                                else sources.describe(self.runtime, kind, record))
                    except (DomainError, ValueError, TypeError, KeyError):
                        continue
                    choices.append(
                        {
                            "kind": kind,
                            "id": r["id"],
                            "label": spec["label"],
                            "last_minor": spec["baseline"],
                            **{k: spec[k] for k in ("adults", "bag_kg", "source_version") if k in spec},
                        }
                    )
            version = self.store.settings(db)["version"]
            for token, candidate in candidates.items():
                if candidate.visible(self.runtime, epoch, version):
                    choices.append({"kind": "catalog", "id": token, "label": candidate.criteria.label(),
                                    "last_minor": None, "test_only": bool(candidate.criteria.search.test_checkout)})
            watches = []
            for row in rows:
                entry = public(row)
                if outcome := self._purchase_state(db, row):
                    entry.update(state=outcome, reason=None)
                watches.append(entry)
            if not watches and not choices:
                return {"watches": [], "sources": []}
            enabled, quiet = self._allowed(db)
            return {"watches": watches, "sources": choices,
                    "background": "off" if not enabled else "quiet" if quiet else "on"}

    def status(self, principal, task, zh):
        """Describe stored progress only. Never poll sellers or expose identifiers to a model."""
        page = self.listing(principal, task, include_sources=False)
        entries = page["watches"]
        watching = [row for row in entries if row["state"] == "watching"]
        hits = sum(row["state"] in {"matched", "ready"} for row in entries)
        changed = any(row["state"] == "changed" for row in entries)
        unavailable = any(row["reason"] for row in watching)
        statements = []
        if hits:
            statements.append((f"有 {hits} 项曾达到目标，请重新核对当前报价。",
                               f"{hits} reached the target. Recheck prices before deciding."))
        if watching:
            count = len(watching)
            if page["background"] == "off":
                statements.append((f"有 {count} 项提醒暂停了，后台跟进已关闭。",
                                   f"{count} paused. Background follow-up is off."))
            elif all(not row["checked_at"] for row in watching):
                statements.append((f"有 {count} 项还在等第一次核价。",
                                   f"Awaiting the first check for {count} price alerts."))
            elif unavailable:
                statements.append((f"还在跟进 {count} 项，最近有报价没能核实。",
                                   f"Tracking {count}. Some recent checks were inconclusive."))
            else:
                statements.append((f"还在跟进 {count} 项，暂时没有新的达标提醒。",
                                   f"Tracking {count}. No new matches on those checks yet."))
        if changed:
            statements.append(("有提醒的原条件已变化，请重新选择。",
                               "Some original terms changed. Review those alerts again."))
        if (watching or hits) and page["background"] == "quiet":
            statements.append(("现在是免打扰时段。", "Quiet hours are in effect."))
        if not statements:
            statements.append(("这里暂时没有进行中的价格提醒。",
                               "There are no active price alerts here."))
        return {"kind": "price_watches", "mode": "local", "saved": False,
                "message": ("" if zh else " ").join(pair[0 if zh else 1] for pair in statements)}

    def create(self, principal, request):
        owner = owner_scope(self.runtime, principal, request.task_id)
        catalog = request.kind == "catalog"
        candidate = (catalog_alerts.candidates(self.runtime, owner, request.task_id).get(request.source_id)
                     if catalog else None)
        now = self.store.clock()
        with self.store.connection(write=True) as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            self._purge(db, now.timestamp())
            epoch = db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]
            if catalog:
                if (not candidate or not candidate.visible(self.runtime, epoch, self.store.settings(db)["version"])
                        or request.task_id and self.runtime.tasks.get(db, request.task_id)["status"] not in OPEN):
                    raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
                chat = candidate.scope[1]
                spec = {"label": candidate.criteria.label(), "baseline": None,
                        "binding": candidate.criteria.model_dump_json(exclude_none=True)}
            else:
                chat, _, spec = self._source(
                    db, request.kind, request.source_id, owner, request.task_id
                )
                if request.kind == "hotel" and request.source_version != spec["source_version"]:
                    raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
            login = db.execute(
                "SELECT expires FROM sessions WHERE token_hash=? AND expires>?", (owner, iso(now))
            ).fetchone()
            if not login:
                raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
            existing = db.execute(
                """SELECT * FROM commerce_price_watches WHERE owner=? AND kind=? AND source_id=? AND epoch=?
                         AND state IN ('watching','ready','matched') AND expires>?""",
                (owner, request.kind, request.source_id, epoch, now.timestamp()),
            ).fetchone()
            if existing:
                expected_end = min(
                    existing["created"] + 3600 * request.hours,
                    datetime.fromisoformat(login["expires"]).timestamp(),
                )
                if abs(existing["expires"] - expected_end) > 0.001:
                    raise DomainError("PRICE_WATCH_ALREADY_ACTIVE", 409)
                if (existing["binding"], existing["ceiling"], existing["cadence"]) != (
                    spec["binding"],
                    request.ceiling_minor,
                    request.interval_minutes,
                ):
                    raise DomainError("PRICE_WATCH_ALREADY_ACTIVE", 409)
                return public(existing)
            count = db.execute(
                "SELECT count(*) FROM commerce_price_watches WHERE owner=? AND expires>? AND state IN ('watching','ready','matched')",
                (owner, now.timestamp()),
            ).fetchone()[0]
            if count >= 8:
                raise DomainError("PRICE_WATCH_LIMIT", 409)
            expires = min(
                now + timedelta(hours=request.hours), datetime.fromisoformat(login["expires"])
            )
            ident = uuid4().hex
            last = spec["baseline"]
            db.execute(
                """INSERT INTO commerce_price_watches(id,owner,chat,task,epoch,kind,source_id,binding,label,ceiling,
                        cadence,expires,state,armed,last_minor,next_check,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'watching',?,?,?,?)""",
                (
                    ident,
                    owner,
                    chat,
                    request.task_id,
                    epoch,
                    request.kind,
                    request.source_id,
                    spec["binding"],
                    spec["label"],
                    request.ceiling_minor,
                    request.interval_minutes,
                    expires.timestamp(),
                    last is None or last > request.ceiling_minor,
                    last,
                    now.timestamp() if catalog else now.timestamp() + 60 * request.interval_minutes,
                    now.timestamp(),
                ),
            )
            return public(
                db.execute("SELECT * FROM commerce_price_watches WHERE id=?", (ident,)).fetchone()
            )

    @staticmethod
    def _purge(db, now):
        db.execute(
            "DELETE FROM commerce_price_watches WHERE expires<=? OR epoch<>(SELECT epoch FROM personal_settings WHERE id=1)",
            (now,),
        )
        db.execute(
            "DELETE FROM commerce_price_watches WHERE owner NOT IN (SELECT token_hash FROM sessions)"
        )

    def stop(self, principal, task, ident):
        with self.store.connection(write=True) as db:
            row = self._own(db, principal, task, ident)
            self.runtime.notify.dismiss_pending(db, "price-watch-" + ident)
            if row["kind"] == "catalog":
                # No payment linkage or merchant data to retain for a query.
                db.execute("DELETE FROM commerce_price_watches WHERE id=?", (ident,))
                return {"stopped": True}
            db.execute(
                "UPDATE commerce_price_watches SET state='stopped',lease=NULL,lease_until=NULL WHERE id=?",
                (ident,),
            )
        return {"stopped": True}

    def queue_check(self, principal, task, ident):
        with self.store.connection(write=True) as db:
            row = self._own(db, principal, task, ident)
            self._authorized(db, row)
            if row["state"] in {"watching", "ready"}:
                db.execute(
                    "UPDATE commerce_price_watches SET next_check=? WHERE id=?",
                    (self.store.clock().timestamp(), ident),
                )
            return public(row)

    def forget(self, db, principal, chat):
        scope = (Conversations.owner(principal), chat)
        for row in db.execute(
            "SELECT id FROM commerce_price_watches WHERE owner=? AND chat=?", scope
        ).fetchall():
            self.runtime.notify.dismiss_pending(db, "price-watch-" + row["id"])
        db.execute("DELETE FROM commerce_price_watches WHERE owner=? AND chat=?", scope)

    def _allowed(self, db):
        prefs = self.runtime.data.preferences(db)
        local = self.store.clock().astimezone(ZoneInfo(self.store.settings(db)["timezone"]))
        return prefs["proactivity"] != "off", is_quiet(prefs, local)

    def advance(self, principal=None, task=None, ident=None, due_only=False):
        now = self.store.clock().timestamp()
        if principal is None:
            with self.store.connection() as db:
                if not db.execute(
                    """SELECT 1 FROM commerce_price_watches WHERE expires<=? OR
                    (state IN ('watching','ready') AND next_check<=? AND (lease IS NULL OR lease_until<=?)) LIMIT 1""",
                    (now, now, now),
                ).fetchone():
                    return
        claim = uuid4().hex
        with self.store.connection(write=True) as db:
            self._purge(db, now)
            if principal:
                row = self._own(db, principal, task, ident)
                if due_only and row["next_check"] > now:
                    return public(row)
                if row["state"] not in {"watching", "ready"}:
                    return public(row)
            else:
                found = db.execute(
                    """SELECT * FROM commerce_price_watches WHERE state IN ('watching','ready') AND next_check<=?
                                   AND (lease IS NULL OR lease_until<=?) ORDER BY next_check,created LIMIT 1""",
                    (now, now),
                ).fetchone()
                if not found:
                    return
                row = dict(found)
                ident = row["id"]
            if row["lease"] and row["lease_until"] > now:
                return public(row)
            try:
                original = self._authorized(db, row)
            except DomainError as e:
                db.execute(
                    "UPDATE commerce_price_watches SET state='changed',reason=?,lease=NULL WHERE id=?",
                    (e.code, ident),
                )
                return public({**row, "state": "changed", "reason": e.code, "lease": None})
            active, quiet = self._allowed(db)
            if not active and not principal:
                db.execute(
                    "UPDATE commerce_price_watches SET next_check=? WHERE id=?", (now + 60, ident)
                )
                return
            deliver = (
                row["state"] == "ready"
                and row["kind"] != "catalog"
                and not quiet
                and row["checked"] is not None
                and now - row["checked"] < 60
            )
            db.execute(
                "UPDATE commerce_price_watches SET lease=?,lease_until=? WHERE id=?",
                (claim, now + 300, ident),
            )

        def guard(connection=None):
            if connection is None:
                with self.store.connection() as db:
                    return guard(db)
            current = connection.execute(
                "SELECT * FROM commerce_price_watches WHERE id=? AND lease=? AND state IN ('watching','ready')",
                (ident, claim),
            ).fetchone()
            if not current:
                raise DomainError("PRICE_WATCH_SCOPE_CHANGED", 409)
            self._authorized(connection, current)
            if not principal and not self._allowed(connection)[0]:
                raise DomainError("PRICE_WATCH_PAUSED", 409)

        value = row["last_minor"]
        reason = None
        if not deliver:
            try:
                if row["kind"] == "catalog":
                    value = catalog_alerts.check(self.runtime, original, guard, row["ceiling"])
                elif row["kind"] == "hotel":
                    value = hotel_alerts.fresh_rate(self.runtime, original, guard)["amount_minor"]
                elif row["kind"] == "shop":
                    value = sources.shop_quote(self.runtime, original, guard)["terms"][
                        "total_minor"
                    ]
                else:
                    value, reason = sources.flight_amount(
                        self.runtime, original, guard, row["ceiling"]
                    )
            except (DomainError, ValueError, TypeError, KeyError, IndexError) as e:
                reason = e.code if isinstance(e, DomainError) else "PRICE_WATCH_QUOTE_UNAVAILABLE"
                value = None
        stamp = self.store.clock()
        due = stamp.timestamp() + row["cadence"] * 60
        with self.store.connection(write=True) as db:
            try:
                guard(db)
            except DomainError as e:
                db.execute(
                    "UPDATE commerce_price_watches SET state=?,lease=NULL,lease_until=NULL,next_check=?,reason=? WHERE id=? AND lease=?",
                    (
                        "watching" if e.code == "PRICE_WATCH_PAUSED" else "changed",
                        due,
                        e.code,
                        ident,
                        claim,
                    ),
                )
                # Commit the released lease even if the user signed out or
                # stopped this watch while its merchant request was in flight.
                return {"state": "closed", "reason": e.code} if principal else None
            enabled, quiet = self._allowed(db)
            armed = (
                row["armed"]
                or (value is not None and value > row["ceiling"])
                or reason == "SHOP_OVER_BUDGET"
            )
            crossed = armed and value is not None and value <= row["ceiling"]
            state = "ready" if crossed else "watching"
            if reason in {
                "PRICE_WATCH_SOURCE_CHANGED",
                "SHOP_TEST_CONFIG",
                "SHOP_TEST_ENROLMENT_EXPIRED",
                "FLIGHT_NUITEE_SANDBOX_DISCONNECTED",
            }:
                state = "changed"
            if crossed and enabled and not quiet:
                due = stamp.timestamp()
            db.execute(
                """UPDATE commerce_price_watches SET state=?, armed=?, last_minor=?,checked=?,reason=?,next_check=?,lease=NULL,lease_until=NULL
                       WHERE id=? AND lease=?""",
                (state, armed, None if row["kind"] == "catalog" else value,
                 stamp.timestamp(), reason, due, ident, claim),
            )
        if crossed and enabled and not quiet:
            self._notify(ident, row["task"], row["kind"])
        if principal:
            with self.store.connection() as db:
                return public(self._own(db, principal, task, ident))

    def _notify(self, ident, task, kind):
        def current(db):
            row = db.execute(
                "SELECT * FROM commerce_price_watches WHERE id=? AND state='ready'", (ident,)
            ).fetchone()
            if not row:
                return False
            try:
                self._authorized(db, row)
            except DomainError:
                return False
            enabled, quiet = self._allowed(db)
            return enabled and not quiet and self.store.clock().timestamp() - row["checked"] < 60

        catalog = kind == "catalog"
        notice = Notice(
            "price-watch-" + ident,
            "commerce_price_watch",
            "Shopify subtotal matched" if catalog else "Test room rate matched" if kind == "hotel" else "Price target reached",
            "发现符合目标小计的商品" if catalog else "测试酒店房价已达标" if kind == "hotel" else "整单价格已达到目标",
            "Open Price alerts in Alice to check the current quote.",
            "打开 Alice 的「价格提醒」核对当前报价。",
            "Recheck current options, shipping and taxes before choosing." if catalog else
            "The original merchant returned a qualifying total.",
            "按原条件重新查货，运费和税费另行核对。" if catalog else
            "原商户返回的整单价符合你设定的目标。",
            task_id=task,
        )
        self.runtime.notify.publish(
            notice,
            quiet=False,
            guard=current,
            on_inbox=lambda db: db.execute(
                "UPDATE commerce_price_watches SET state='matched' WHERE id=? AND state='ready'",
                (ident,),
            ),
        )

    def review(self, principal, chat, ident, key):
        if not chat:
            raise DomainError("PRICE_WATCH_SCOPE_CHANGED", 409)
        owner = owner_scope(self.runtime, principal, chat.task_id)
        if chat.owner != owner:
            raise DomainError("PRICE_WATCH_SCOPE_CHANGED", 409)

        def guard(connection=None):
            if connection is None:
                with self.store.connection() as db:
                    return guard(db)
            item = self._own(connection, principal, chat.task_id, ident)
            if item["state"] not in ACTIVE:
                raise DomainError("PRICE_WATCH_INACTIVE", 409)
            return item, self._authorized(connection, item)

        watch, original = guard()
        if watch["kind"] == "hotel":
            raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)
        if watch["kind"] == "catalog":
            return "catalog", catalog_alerts.review(self.runtime, original, watch, principal, chat, key, guard)
        result = sources.purchase_review(
            self.runtime, watch["kind"], original, watch, principal, chat, key, guard
        )
        with self.store.connection(write=True) as db:
            guard(db)
            db.execute(
                "INSERT OR IGNORE INTO commerce_price_watch_reviews(watch_id,review_id) VALUES(?,?)",
                (ident, result["id"]),
            )
        return watch["kind"], result


def asks_status(text):
    """An explicit progress question reads the existing ledger even when Sol is offline."""
    words = text.strip().rstrip("。！？!?.").strip()
    if re.fullmatch(
        r"(?:查看|打开|打開|看看|看一下)?(?:我的)?(?:价格|價格|到价|到價)提醒(?:进度|進度|怎么样了|怎麼樣了|有结果了吗|有結果了嗎)?"
        r"|(?:show |open |check )?(?:my )?price (?:watches|alerts)(?: status)?",
        words, re.I,
    ):
        return True
    # Only a read. A new limit, a revision, cancellation, or mixed request
    # still goes through normal intent handling and the original approval flow.
    if len(words) > 160 or re.search(
        r"取消|停止|[关關]掉|不用|[别別]|不要|修改|改成|重[设設]|新建|[设設]置|[删刪]除|再[查找]|"
        r"低[于於过過]|降[到至]|跌[穿到至]|以下|[港美]元|港[币幣]|\$|"
        r"\b(?:change|set|create|add|remove|delete|cancel|stop|disable|below|under|buy|book|pay)\b",
        words, re.I,
    ):
        return False
    following = re.search(
        r"(?:到[价價]|降[价價]|[价價]格)提醒|(?:盯|留意|跟[进進]|追[踪蹤]|留心|关注|關注).{0,18}[价價]|"
        r"[价價]格.{0,12}(?:盯|留意|跟[进進])|\bprice (?:watch(?:es)?|alerts?|trackers?)\b",
        words, re.I,
    )
    return bool(following and re.search(
        r"[进進]展|[进進]度|[结結]果|合[适適]的|后[来來]|後來|怎[么麼][样樣]|消息|[达達][标標]|"
        r"\b(?:updates?|status|progress|matched|matches|any news|reached)\b", words, re.I,
    ))


def wants_panel(text):
    return asks_status(text) or bool(
        re.fullmatch(
            r"(?:[帮幫]我)?(?:[盯跟]价|[盯跟]價|(?:查看|打开|打開|管理|设置|設置)?(?:我的)?(?:价格|價格|到价|到價)提醒)|(?:open |show |manage )?(?:my )?price (?:watches|alerts)",
            text.strip().rstrip("。！？!?.").strip(),
            re.I,
        )
    )


def contextual_draft(runtime, principal, chat, reference, words, zh):
    units = None
    if reference and reference[0] == "product":
        view = runtime.shop_catalogue.read(principal, chat, reference[1])
        if view:
            units = view["query"].get("quantity") or 1
    return draft(reference, words, zh, units=units)


def draft(reference, words, zh, *, units=None):
    """Offer a review only. The original list supplies the source, never a model ID."""
    target = requested_target(words)
    kind = reference and {"product": "catalog", "flight": "air", "basket": "shop", "hotel": "hotel"}.get(reference[0])
    requested = (target or {}).get("kind")
    if kind and (not requested or requested == kind or (requested, kind) == ("shop", "catalog")):
        target = {**(target or {}), "kind": kind, "source_id": reference[1]}
    if target and "ceiling_minor" in target and re.search(
        r"每(?:一)?[件个個本条條双雙套位人晚日间間张張]|[单單][价價]|\b(?:each|per (?:unit|item|person|room|night)|apiece)\b",
        words, re.I,
    ):
        unit = target.pop("ceiling_minor")
        if (target.get("kind") == "catalog" and units and units * unit <= 10**9
                and not re.search(r"每[位人晚日间間]|总[价额]|總[價額]|合[计計]|合起来|加起来|total|combined|per (?:person|room|night)", words, re.I)):
            target.update(ceiling_minor=unit * units, unit_minor=unit, quantity=units)
        else:
            target["requires_amount"] = True
    message = ("已打开价格提醒，请核对条件后再开启。" if zh else
               "Review the conditions before starting a price alert.")
    if target and target.get("kind") == "catalog":
        if re.search(r"到手|含税|包邮|包郵|运费|運費|连税|連稅|税费|稅費|shipping|delivered|tax", words, re.I):
            target.pop("ceiling_minor", None)
            target.pop("unit_minor", None)
            target.pop("quantity", None)
            target["requires_amount"] = True
        message = ("请核对搜索条件和商品小计，运费和税费另计。确认后我才开始盯价。" if zh else
                   "Check the search and subtotal, excluding delivery and tax. Confirm to start watching.")
    if target and target.get("kind") == "hotel":
        message = ("请先选好测试房型，再确认住宿总价提醒。现在还没开始跟进。" if zh else
                   "Choose a test room and confirm the stay price alert. Monitoring has not started.")
    return {"kind": "price_watches", "mode": "local", "saved": False, "message": message,
            **({"watch_draft": target} if target else {})}


def requested_target(text):
    """Prefill the buyer's reminder review. Starting it remains an explicit choice."""
    # "Don't buy yet, just notify me" negates the purchase, not the alert.
    # Leave every other negation intact. A price target only prefills a form.
    words = re.sub(
        r"(?:[别別]|不要|不用|不必|唔好)(?:再|先|急[着著]|自[动動]|直接|替我|[帮幫]我)*"
        r"(?:下[单單]|付[款钱錢]|支付|扣款|[购購]?[买買]|[订訂][票房])|"
        r"\b(?:don['’]t|do not|never) (?:automatically )?(?:buy|pay|order|book|place an order)\b",
        "", text.strip(), flags=re.I,
    )
    if re.search(
        r"别|別|不要|不用|不必|无需|無需|唔好|停止|关掉|關掉|取消|don['’]t|do not|stop|cancel|股票|基金|虚拟币|比特币|crypto|bitcoin|exchange rate",
        words,
        re.I,
    ) or not re.search(
        r"提醒我|通知我|告诉我|告訴我|同我[讲講]|提我|[盯睇][价價]|notify me|alert me|let me know", words, re.I
    ):
        return None
    condition = re.search(
        r"降[至到]|跌[至到穿]|低[于於过過]|少[于於]|不超[过過]|以内|以內|以下|总价到|總價到|到手价到|"
        r"\b(?:under|below|less than|at most|drops? to|at or below|or less)\b",
        words,
        re.I,
    )
    if not condition:
        return None
    normalized = re.sub(r"(?<=[0-9零一二三四五六七八九十百千万萬])\s+(?=港[元币幣])", "", words)
    value = single_hkd_amount(normalized)
    if not value or re.search(
        r"美元|美金|人民币|人民幣|英镑|英鎊|欧元|歐元|日元|\b(?:USD|CNY|GBP|EUR|JPY)\b", words, re.I
    ):
        return {"requires_amount": True}
    strict = bool(
        re.search(r"低[于於过過]|少[于於]|跌穿|\b(?:under|below|less than)\b", words, re.I)
    ) and not re.search(r"或低[于於]|at or below|or less", words, re.I)
    ceiling = value["minor"] - int(strict)
    if not 0 < ceiling <= 10**9:
        return None
    air = bool(re.search(r"[机機]票|航班|票[价價]|airfare|flight|\bfare\b", words, re.I))
    shop = bool(
        re.search(
            r"商品|购物|購物|整篮|整籃|到手|清单|清單|购物车|basket|cart|notebook|product",
            words,
            re.I,
        )
    )
    hotel = bool(re.search(r"酒店|房价|房價|房型|hotel|room rate", words, re.I))
    requested = [k for k, present in (("air", air), ("shop", shop), ("hotel", hotel)) if present]
    return {"ceiling_minor": ceiling, **({"kind": requested[0]} if len(requested) == 1 else {})}
