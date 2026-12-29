"""Owner-only checkout from an original Kiwi research receipt. Models can open a review only."""

from contextlib import nullcontext
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os

from .. import browser_research
from ..calendar import iso
from ..commerce_review import ChatReviews
from ..shop_checkout.provider import WooSandbox
from ..store import DomainError
from . import checkout_source as sources
from . import seller_verification
from . import agency_aftercare, agency_cancellation, agency_checkout, cancelled_calendar, issued_calendar, market_search, nuitee_checkout, preferences
from .agency_card import AgencyTestCard
from .nuitee_sandbox import AGENCY_SETTLEMENT, NAME as NUITEE, PRODUCTION, NuiteeProductionRates, NuiteeSandbox
from .timetable import departure_day
from .fare_lookups import FareLookups
from .nuitee_travellers import FIXTURES, display_name


PAYMENT_STATES = {
    "submitting",
    "processing",
    "held",
    "bank_approval",
    "needs_attention",
    "uncertain",
    "completed",
    "failed",
} | nuitee_checkout.CARD_STATES | agency_cancellation.STATES
PUBLIC_OFFER = (
    "currency",
    "total_minor",
    "fare_minor",
    "ready",
    "reason",
    "outbound",
    "inbound",
    "passenger_count",
    "checked_bags",
    "checked_bag_kg",
    "booking_url",
    "fare_conditions",
    "conditions_source",
)
PUBLIC_RECEIPT = (
    "state",
    "held_minor",
    "charged_minor",
    "supplier_settled_minor",
    "currency",
    "pnr",
    "action_url",
    "reason",
    "missing_fields",
    "ticket_numbers",
    "ticket_holders",
    "processor_status",
    "last_verified",
)


class LiveFlightCheckouts(ChatReviews):
    enabled = True
    # This marker is written only by the one-confirmation classroom purchase.
    # Finishing a commissioned transaction is independent of proactive messages.
    follow_approval = "$.agency_recovery_epoch"
    follow_requires_proactivity = False
    follow_states = ("processing", "uncertain", "ticketed_payment_pending", "paid_pending_ticket", *agency_cancellation.PENDING)

    def __init__(self, runtime):
        super().__init__(runtime, "LIVE_FLIGHT")
        self.nuitee = NuiteeSandbox(runtime)
        self.production_rates = NuiteeProductionRates(runtime)
        self.classroom = os.getenv("DESK_CLASSROOM_COMMERCE") == "1"
        merchant = runtime.shop_orders.classroom_provider
        # An updated flight enrolment must not replace the merchant attached
        # to historical store orders. Never use the archive for new effects.
        flight_profile = os.getenv("DESK_FLIGHT_TEST_MERCHANT_CONFIG")
        self._prior_card_for_reads = None
        if flight_profile:
            self._prior_card_for_reads = AgencyTestCard(merchant) if merchant else None
            merchant = WooSandbox(flight_profile, classroom=True)
        self.agency_card = AgencyTestCard(merchant) if merchant else None
        # Temporary CLI test merchants expire. Stop advertising their capture
        # path for new requests, but retain the original account for lookups.
        expiry = os.getenv("DESK_TEST_MERCHANT_EXPIRES")
        self.test_merchant_expires = date.fromisoformat(expiry) if expiry else None
        self.lookups = None

    def start_lookups(self):
        if self.lookups is None:
            self.lookups = FareLookups(self)

    def stop_lookups(self):
        if self.lookups:
            self.lookups.close()
            self.lookups = None

    def _request_rates(self, principal, chat_id, row, *, start_only=False):
        if self.lookups and row.get("provider") in {NUITEE, PRODUCTION}:
            self.lookups.start(row, self.owner(principal), chat_id)
        else:
            market_search.poll(self, principal, row, start_only=start_only)

    @property
    def test_purchase_available(self):
        return bool(self.nuitee.account().get("connected")) and not self.test_payment_issue

    @property
    def test_payment_issue(self):
        if self.test_merchant_expired:
            return "SHOP_TEST_ENROLMENT_EXPIRED"
        if not self.agency_card:
            return "FLIGHT_CLASSROOM_NOT_CONNECTED"
        return self.agency_card.unavailable_reason()

    def read_original_payment(self, session, offer):
        """Route only a status read by the merchant sealed at approval."""
        for card in (self.agency_card, self._prior_card_for_reads):
            if card is None:
                continue
            try:
                account = card.account()
            except DomainError:
                continue
            if session.get("merchant") == account:
                return card.read(session, offer)
        raise DomainError("PURCHASE_ORIGINAL_UNAVAILABLE", 409)

    @property
    def test_merchant_expired(self):
        return self.test_merchant_expires is not None and (
            self.store.clock().astimezone(timezone.utc).date() >= self.test_merchant_expires
        )

    @property
    def live_supplier(self):
        return "letsfg" if self.runtime.letsfg_enabled else PRODUCTION

    def _retired(self, row):
        return not self.runtime.letsfg_enabled and row.get("provider", "letsfg") == "letsfg"

    def forget_chat(self, principal, chat, db=None):
        from ..conversation import Conversations

        owner = Conversations.owner(principal)
        if not owner:
            return
        with self.lock, (nullcontext(db) if db is not None else self.store.connection(write=True)) as db:
            db.execute(
                "UPDATE live_flight_checkouts SET chat='',serial=serial+1 WHERE owner=? AND chat=?",
                (owner, chat),
            )
            db.execute(
                """UPDATE assistant_replies SET result='{"kind":"live_flight_checkout","retired":true}' WHERE
                json_extract(result,'$.live_scope.login')=? AND json_extract(result,'$.live_scope.chat')=?""",
                (owner, chat),
            )

    def pending_reviews(self, db, chat, now, limit):
        """Read only the selected, unexpired offer. The private checkout still owns payment."""
        rows = db.execute(
            """SELECT c.id, json_extract(c.data,'$.source.label') AS title,
                      json_extract(c.data,'$.reason') AS reason,
                      json_extract(c.data,'$.provider') AS provider,
                      json_extract(offer.value,'$.currency') AS currency,
                      json_extract(offer.value,'$.total_minor') AS amount,
                      json_extract(offer.value,'$.account_version') AS account_version
               FROM live_flight_checkouts c LEFT JOIN json_each(c.data,'$.offers') AS offer
                 ON offer.key=json_extract(c.data,'$.selected')-1
               WHERE c.owner=? AND c.chat=? AND json_extract(c.data,'$.task_id') IS ?
                 AND json_extract(c.data,'$.active')=1 AND json_extract(c.data,'$.state')='review'
                 AND json_extract(c.data,'$.expires')>?
               ORDER BY c.rowid DESC LIMIT ?""",
            (chat.owner, chat.id, chat.task_id, iso(now), limit + 1),
        ).fetchall()
        if not rows:
            return [], False
        visible = []
        for row in rows:
            account = self._account(dict(row))
            if account.get("connected") and account.get("version") == row["account_version"] and row["account_version"] and type(row["amount"]) is int and row["amount"] >= 0:
                visible.append(row)
        return visible[:limit], len(rows) > limit or len(visible) != len(rows)

    def _write(self, principal, row, **fields):
        with self.store.connection(write=True) as db:
            if principal is not None:
                self.runtime.personal_context.require_owner_transaction(db, principal)
            elif "_follow" not in row:
                raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
            # _write_row checks the current login, privacy scope and original serial.
            if fields.get("approved_minor") is not None and row.get("settlement")==AGENCY_SETTLEMENT:
                self.runtime.price_watches.claim_purchase(db,"air",row)
            row.pop("published_counts", None)
            row.update(fields, version=row["version"] + 1)
            self._write_row(db, row)
        return row

    def authorize_effect(self, principal, row, *, purchase=False):
        # A deferred purchase can cross the merchant deadline between approval,
        # the bank hold and ticket issuance. Keep original receipts readable.
        if purchase and self.test_merchant_expired:
            raise DomainError("SHOP_TEST_ENROLMENT_EXPIRED", 409)
        with self.store.connection() as db:
            valid = db.execute(
                "SELECT 1 FROM live_flight_checkouts WHERE id=? AND serial=? AND chat!='' AND json_extract(data,'$.active')=1",
                (row["id"], row["_serial"]),
            ).fetchone()
            if not valid:
                raise DomainError("LIVE_FLIGHT_REVIEW_CHANGED", 409)
            if principal is not None:
                self.runtime.personal_context.require_owner_transaction(db, principal)
                return
            owner, chat, scope = row["_follow"]
            if self._follow_scope(db, owner, chat, row["id"]) != scope or scope[-1] != row.get("agency_recovery_epoch"):
                raise DomainError("COMMERCE_FOLLOW_SCOPE_CHANGED", 409)

    def read(self, ident, owner, chat, *, following=False):
        with self.lock:
            row = self._read_row(ident, owner, chat, following)
            if not row or not following:
                return self._view(row) if row else None
            if (not self.agency_card or row.get("settlement") != AGENCY_SETTLEMENT
                or not row.get("active") or not row.get("card_session") or row["state"] not in self.follow_states):
                return None
            if row["next_read"] > self.store.clock().timestamp():
                return None
            if row["_follow"][2][-1] != row.get("agency_recovery_epoch"):
                # A new privacy epoch requires the owner to revisit the original
                # order. Retire just its background admission to unblock other work.
                self._write(None, row, agency_recovery_epoch=None)
                return None
            self.authorize_effect(None, row)
            # A crashed or concurrently running worker shares the same original
            # supplier and payment keys. Back off when a remote reply stays unclear.
            attempts = min(row.get("recovery_attempts", 0) + 1, 7)
            self._write(None, row, recovery_attempts=attempts,
                        next_read=self.store.clock().timestamp() + min(15 * 2 ** (attempts - 1), 900))
            if row.get("cancellation"):
                return agency_cancellation.reconcile(self, None, row, settle=True)
            return agency_checkout.reconcile(self, None, row)

    def finish_approved(self, ident, owner, chat):
        try:
            self.read(ident, owner, chat, following=True)
        except DomainError as error:
            if error.code not in {"COMMERCE_FOLLOW_SCOPE_CHANGED", "LIVE_FLIGHT_REVIEW_CHANGED", "LIVE_FLIGHT_NOT_FOUND"}:
                raise

    def _rows(self, principal, chat):
        owner = self.owner(principal)
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            return [
                dict(json.loads(r["data"]), _serial=r["serial"])
                for r in db.execute(
                    "SELECT data,serial FROM live_flight_checkouts WHERE owner=? AND chat=? ORDER BY rowid DESC",
                    (owner, chat),
                )
            ]

    def bind(self, principal, chat, proposal):
        if (
            not chat
            or not sources.is_kiwi(proposal)
            or not self.runtime.personal_context.visible(principal)
        ):
            return None
        owner = self.owner(principal)
        with self.store.connection() as db:
            saved = db.execute(
                "SELECT kind,data FROM assistant_proposals WHERE id=?", (proposal["id"],)
            ).fetchone()
        if not saved or not sources.is_kiwi(
            {"kind": saved["kind"], "data": json.loads(saved["data"])}
        ):
            return None
        key = f"original-kiwi/{owner}/{chat.id}/{proposal['id']}"
        with self.runtime.voice.conversations.lock:
            if self.runtime.voice.conversations.entries.get(chat.id) is not chat:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
            return self.insert(
                {"proposal_id": proposal["id"], "active": False, "opened_at": iso(self.store.clock())},
                key,
                principal,
                chat,
                state="research",
            )

    def last_proposal(self, chat):
        with self.store.connection() as db:
            r = db.execute(
                """SELECT p.id,p.data FROM live_flight_checkouts c
                JOIN assistant_proposals p ON p.id=json_extract(c.data,'$.proposal_id')
                JOIN sessions s ON s.token_hash=c.owner AND s.expires>?
                WHERE c.chat=? AND c.owner=? AND json_extract(c.data,'$.task_id') IS ?
                ORDER BY c.rowid DESC LIMIT 1""",
                (iso(self.store.clock()), chat.id, chat.owner, chat.task_id),
            ).fetchone()
            if not r or self.store.settings(db)["hide_private"]:
                return None
            return {"id": r["id"], "kind": "browser_research", "data": json.loads(r["data"])}

    def provider_for(self, row):
        if self._retired(row):
            raise DomainError("FLIGHT_LETSFG_RETIRED", 409)
        provider = row.get("provider")
        if provider == NUITEE:
            return self.nuitee
        if provider == PRODUCTION:
            return self.production_rates
        return self.runtime.live_flight_provider

    def _account(self, row=None):
        if row and row.get("provider") in {NUITEE, PRODUCTION}:
            return self.provider_for(row).account()
        if not self.runtime.letsfg_enabled:
            return {"connected": False}
        auth = getattr(self.runtime, "letsfg_auth", None)
        return auth.account() if auth else {"connected": False}

    def add_missing_baggage(self, principal, chat, ident, weight):
        """A late voice clause can refine only the original, unselected read."""
        with self.lock:
            row = self._get(ident, self.owner(principal), chat.id)
            market = row.get("market")
            if (not market or market.get("checked_bag_kg") or row.get("selected") is not None
                    or not row.get("active") or row.get("approved_minor") is not None
                    or row.get("card_session") or row.get("price_watch_origin")
                    or row.get("provider") not in {NUITEE, PRODUCTION}
                    or row["state"] not in {"searching", "offers", "market_empty"}
                    or row.get("task_id") != chat.task_id
                    or self.runtime.voice.conversations.entries.get(chat.id) is not chat
                    or not row.get("account_version") or self._account(row).get("version") != row["account_version"]):
                return None
            request = market_search.MarketFlightRequest.model_validate({**market, "checked_bag_kg": weight})
            self._write(principal, row, **market_search.initial(request, self.store.clock()), state="searching",
                        source=None, seller_check=None, seller_history=[], reason=None)
            self._request_rates(principal, chat.id, row, start_only=True)
            return self._view(row)

    def start_market(
        self, principal, chat, arguments, key, *, provider=None, agency=False,
        price_watch_origin=None, validate_source=None, start_only=False,
    ):
        request = market_search.MarketFlightRequest.model_validate(arguments)
        with self.lock:
            provider = provider or self.live_supplier
            data = market_search.initial(request, self.store.clock())
            data["opened_at"] = iso(self.store.clock())
            if price_watch_origin:
                data["price_watch_origin"]=price_watch_origin
            if self.classroom or agency:
                if self.test_merchant_expired:
                    raise DomainError("SHOP_TEST_ENROLMENT_EXPIRED", 409)
                if not self.agency_card:
                    raise DomainError("FLIGHT_CLASSROOM_NOT_CONNECTED", 409)
                provider = NUITEE
                data["settlement"] = AGENCY_SETTLEMENT
            data["provider"] = provider
            if self._retired(data):
                raise DomainError("FLIGHT_LETSFG_RETIRED", 409)
            account = self._account(data)
            data["account_version"] = account.get("version") if account.get("connected") else None
            state = "searching" if data["account_version"] else "source"
            if provider == PRODUCTION and state == "source":
                data["reason"] = self.production_rates.missing_key
            row = self.insert(data, f"market/{self.owner(principal)}/{chat.id}/{key}", principal, chat, state=state,validate_source=validate_source)
            if row["state"] not in PAYMENT_STATES and not self._sync_source(principal, row):
                return self._view(row)
            if row["state"] == "searching" and row["version"] == 1:
                self._request_rates(principal, chat.id, row, start_only=start_only)
            return self._view(row)

    @staticmethod
    def _offer_query(row, offer):
        if row.get("market"):
            request = market_search.MarketFlightRequest.model_validate(row["market"])
            return request.query(market_search.route_for(row, offer))
        return sources.query_for(row["source"])

    @staticmethod
    def _offer_source(row, offer):
        return market_search.source_for(row, offer) if row.get("market") else row["source"]

    def _payable(self, row, offer):
        if row.get("market") and market_search.route_for(row, offer)["state"] != "offers":
            return False
        checks = [*(row.get("seller_history") or []), row.get("seller_check") or {}]
        for check in reversed(checks):
            if (
                check.get("seller") == "LetsFG"
                and check.get("status") == "page_verified"
                and (check.get("search_id"), check.get("offer_id"))
                == (offer["search_id"], offer["offer_id"])
            ):
                if check.get("page_total_minor") != offer.get("total_minor"):
                    return False
                break
        return sources.payable(self._offer_source(row, offer), offer)

    def _view(self, row):
        opened = row.get("opened_at")
        if not opened and row.get("market") and row.get("search_deadline"):
            # Older quotes stored the start of the supplier window as its deadline.
            try:
                opened = iso(datetime.fromisoformat(row["search_deadline"]) - market_search.SEARCH_WINDOW)
            except (TypeError, ValueError):
                pass
        if self._retired(row):
            # The original receipt and trip still exist locally. Remove all
            # action-bearing references from the old seller's presentation.
            return {
                "id": row["id"], "version": row["version"], "state": "retired_supplier",
                **({"opened_at": opened} if opened else {}),
                "provider": "letsfg", "market": row.get("market"),
                "source": {k: v for k, v in (row.get("source") or {}).items() if k == "request"},
                "selected": row.get("selected"),
                "reason": "FLIGHT_LETSFG_RETIRED", "connected": False,
                "receipt": {k: v for k, v in row.get("receipt", {}).items()
                            if k in PUBLIC_RECEIPT and k != "action_url"},
            }
        source = row.get("source")
        options = row.get("offers") or []
        adults = (row.get("market") or {}).get("adults", 1)
        # Only an untouched booking may report a known pre-payment refusal.
        # A submitted record retains its original pending or settled state.
        issue = (self.test_payment_issue if row["state"] == "review"
                 and row.get("settlement") == AGENCY_SETTLEMENT
                 and row.get("approved_minor") is None and not row.get("card_session") else None)
        party = ([display_name(p) for p in FIXTURES[:adults]]
                 if row.get("settlement") == AGENCY_SETTLEMENT and type(adults) is int and 1 <= adults <= len(FIXTURES)
                 else [])
        return {
            "id": row["id"],
            **({"opened_at": opened} if opened else {}),
            "version": row["version"],
            "state": row["state"],
            **({"market": row["market"], "routes": [
                {k: route[k] for k in ("origin", "destination", "state", "reason") if k in route}
                for route in row.get("route_searches", [])
            ]} if row.get("market") else {}),
            "provider": row.get("provider", "letsfg"),
            **({"authorization_only": True} if nuitee_checkout.hosted_test_authorized(row) else {}),
            **({"test_travellers": party} if party else {}),
            **issued_calendar.display(self, row),
            **cancelled_calendar.display(self,row),
            **({"settlement": AGENCY_SETTLEMENT} if row.get("settlement") == AGENCY_SETTLEMENT else {}),
            **({"refund_estimate": {**row["refund_estimate"], "expired": row["refund_estimate"]["expires"] <= iso(self.store.clock())}}
               if row.get("refund_estimate") else {}),
            **({"cancellation": {k:v for k,v in row["cancellation"].items() if k in {
                "stage","final","requested_at","airline_status","card_refunded_minor","net_minor"
            }}} if row.get("cancellation") else {}),
            "connected": bool(self._account(row).get("connected")),
            **({"test_search_available": (
                type(adults) is int and 1 <= adults <= len(FIXTURES)
                and bool(self.nuitee.account().get("connected"))
            )} if row.get("market") and row.get("provider") == PRODUCTION else {}),
            "source": (
                {k: v for k, v in source.items() if k not in {"job_id", "evidence"}}
                if source
                else None
            ),
            "choices": [
                {
                    **{k: o.get(k) for k in PUBLIC_OFFER},
                    "number": i + 1,
                    "payable": not issue and self._payable(row, o),
                }
                for i, o in enumerate(options)
            ],
            "seller_check": {
                k: v
                for k, v in (row.get("seller_check") or {}).items()
                if k in {"seller", "status", "observed_at", "page_total_minor", "page_weight_kg"}
            },
            "checked_sellers": [
                entry["seller"]
                for entry in (row.get("seller_history") or [])
                if entry.get("number") == row.get("selected")
            ],
            "alternatives_checked": row.get("alternatives_checked"),
            "selected": row.get("selected"),
            "reason": issue or row.get("reason"),
            **({"payment_unavailable": True} if issue else {}),
            **({"revised_terms": row["revised_terms"]} if row.get("revised_terms") and row["state"] == "needs_attention" else {}),
            "required_fields": row.get("required_fields", []),
            "receipt": {
                k: row["receipt"][k] for k in PUBLIC_RECEIPT if k in row.get("receipt", {})
            },
        }

    def _sync_source(self, principal, row):
        if self._retired(row):
            return False
        owner = self.owner(principal)
        if row.get("market"):
            account = self._account(row)
            version = account.get("version") if account.get("connected") else None
            if version != row.get("account_version"):
                self._write(principal, row, account_version=version, state="source", source=None,
                            offers=[], selected=None, route_searches=[], seller_check=None,
                            seller_history=[], reason=(
                                "FLIGHT_NUITEE_PRODUCTION_KEY_REQUIRED" if row.get("provider") == PRODUCTION
                                else "LETSFG_ACCOUNT_CHANGED"
                            ))
                return False
            return True
        try:
            state, source = sources.original(self.runtime, row["proposal_id"], owner)
        except DomainError as error:
            if error.code in {
                "DRAFT_NOT_FOUND",
                "COMPUTER_READBACK_CHANGED",
                "RUN_SESSION_EXPIRED",
                "PROVIDER_CONTEXT_CHANGED",
                "COMPUTER_SOURCE_CHANGED",
                "COMPUTER_CLEANUP_REQUIRED",
            }:
                state, source = "source_unavailable", None
            else:
                raise
        if source is None or (
            row.get("origin_digest") and sources.source_digest(source) != row["origin_digest"]
        ):
            state = "source_changed" if source and row.get("origin_digest") else state
            if row["state"] != state or not row.get("active"):
                self._write(
                    principal,
                    row,
                    state=state,
                    source=None,
                    active=True,
                    offers=[],
                    selected=None,
                    reason="original_result_changed" if state == "source_changed" else None,
                )
            return False
        if not row.get("source") or not row.get("active"):
            self._write(
                principal,
                row,
                source=source,
                origin_digest=sources.source_digest(source),
                active=True,
                state="source",
                reason=None,
            )
        return True

    def _choices(self, principal, chat, rows):
        options = []
        for row in rows[:5]:
            try:
                state, src = sources.original(
                    self.runtime, row["proposal_id"], self.owner(principal)
                )
            except DomainError as error:
                if error.code in {
                    "DRAFT_NOT_FOUND",
                    "COMPUTER_READBACK_CHANGED",
                    "RUN_SESSION_EXPIRED",
                    "PROVIDER_CONTEXT_CHANGED",
                    "COMPUTER_SOURCE_CHANGED",
                    "COMPUTER_CLEANUP_REQUIRED",
                }:
                    continue
                raise
            if state == "source":
                options.append(
                    {
                        "proposal_id": row["proposal_id"],
                        "request": src["request"],
                        "label": src["label"],
                        "listed_minor": src["listed_minor"],
                        "currency": src["currency"],
                    }
                )
        return {"state": "choose_source" if options else "no_source", "sources": options}

    def start(self, principal, chat, proposal_id=None):
        if not chat:
            raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
        owner = self.owner(principal)
        if chat.owner != owner:
            raise DomainError("CONVERSATION_NOT_FOUND", 404)
        with self.lock:
            rows = self._rows(principal, chat.id)
            if not proposal_id and rows and rows[0].get("market"):
                return self.view(principal, chat.id, rows[0]["id"])
            if not self.runtime.letsfg_enabled:
                if proposal_id:
                    raise DomainError("FLIGHT_LETSFG_RETIRED", 409)
                return {"state": "no_source", "sources": []}
            rows = [row for row in rows if not row.get("market")]
            if not rows and (ref := browser_research.current_chat_quote(self.runtime, chat)):
                if (
                    ref.get("record_verified")
                    and (ref.get("quote") or {}).get("supplier", {}).get("provider") == "Kiwi.com"
                ):
                    proposal_id = proposal_id or ref["proposal_id"]
            legacy = (
                sources.old_results(self.store, owner, chat.task_id, proposal_id)
                if not rows or proposal_id
                else []
            )
            if proposal_id:
                selected = next((r for r in rows if r["proposal_id"] == proposal_id), None)
                if not selected and any(r["proposal_id"] == proposal_id for r in legacy):
                    with self.store.connection() as db:
                        p = db.execute(
                            "SELECT data FROM assistant_proposals WHERE id=?", (proposal_id,)
                        ).fetchone()
                    selected = self.bind(
                        principal,
                        chat,
                        {
                            "kind": "browser_research",
                            "id": proposal_id,
                            "data": json.loads(p["data"]),
                        },
                    )
                if not selected:
                    raise DomainError("FLIGHT_SOURCE_NOT_FOUND", 404)
            elif len(rows) == 1:
                selected = rows[0]
            else:
                return self._choices(principal, chat, rows or legacy)
            if selected["state"] not in PAYMENT_STATES:
                self._sync_source(principal, selected)
            return self._view(selected)

    def view(self, principal, chat, ident):
        row = self._get(ident, self.owner(principal), chat)
        if not row.get("active"):
            raise DomainError("FLIGHT_CHECKOUT_NOT_FOUND", 404)
        if self._retired(row):
            return self._view(row)
        if row.get("settlement") == AGENCY_SETTLEMENT and row["state"] in PAYMENT_STATES:
            # A GET observes verified progress while the desk is waiting on the bank or airline.
            return self._view(row)
        with self.lock:
            if row.get("market") and row["state"] not in PAYMENT_STATES:
                if not self._sync_source(principal, row):
                    return self._view(row)
            if row["state"] in {"waiting_source", "research"}:
                self._sync_source(principal, row)
            elif row["state"] == "seller_verification":
                self._finish_seller_check(principal, row)
            return self._view(row)

    def _search(self, principal, row, *, poll=False):
        source = row["source"]
        if source["currency"] != "HKD":
            return self._write(
                principal,
                row,
                state="seller_only",
                reason="currency_not_supported",
                offers=[],
                selected=None,
            )
        if not self._account().get("connected"):
            return self._write(
                principal,
                row,
                state="source",
                reason="LETSFG_CONNECT_REQUIRED",
                offers=[],
                selected=None,
            )
        if (
            source["request"]["departure"]
            < departure_day(self.store.clock(), source["request"]["origin"]).isoformat()
        ):
            return self._write(
                principal,
                row,
                state="seller_only",
                reason="travel_date_passed",
                offers=[],
                selected=None,
            )
        try:
            query = sources.query_for(source)
        except ValueError:
            return self._write(
                principal,
                row,
                state="seller_only",
                reason="party_or_baggage_not_supported",
                offers=[],
                selected=None,
            )
        provider = self.runtime.live_flight_provider
        result = provider.search(
            query, principal=principal, search_id=row.get("search_id") if poll else None
        )
        offers = [o for o in result.get("offers", []) if sources.compatible(source, o)][:8]
        state = (
            "searching"
            if result["state"] == "searching"
            else ("offers" if offers else "seller_only")
        )
        return self._write(
            principal,
            row,
            state=state,
            search_id=result.get("search_id"),
            offers=offers,
            selected=None,
            seller_check=None,
            seller_history=[],
            alternatives_checked=None,
            receipt={},
            reason=result.get("reason")
            or (None if offers or state == "searching" else "no_matching_offer"),
        )

    def _refresh_offer(self, principal, row, number):
        if not 1 <= number <= len(row.get("offers", [])):
            raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
        old = row["offers"][number - 1]
        if row.get("market") and market_search.route_for(row, old)["state"] != "offers":
            raise DomainError("FLIGHT_SEARCH_UPDATING", 409)
        source = self._offer_source(row, old)
        result = self.provider_for(row).reprice(
            self._offer_query(row, old), old["search_id"], old["offer_id"], principal=principal
        )
        if result.get("state") == "searching":
            raise DomainError("FLIGHT_SEARCH_UPDATING", 409)
        offer = next(
            (
                o
                for o in result.get("offers", [])
                if o.get("offer_id") == old["offer_id"]
                and o.get("search_id") == old["search_id"]
                and sources.compatible(source, o)
                and (not (row.get("market") or {}).get("avoid_calendar_conflicts") or market_search.calendar_clear(self.store, o))
            ),
            None,
        )
        if not offer:
            self._write(
                principal,
                row,
                state="source",
                reason="offer_expired_or_changed",
                offers=[],
                selected=None,
            )
            return None
        changed = sources.consent_terms(offer) != sources.consent_terms(old)
        if (
            not self._payable(row, offer)
            or changed
            or row.get("selected") != number
            or row["state"] != "review"
        ):
            choices = list(row["offers"])
            choices[number - 1] = offer
            state = "review" if self._payable(row, offer) else "seller_only"
            if row.get("provider") == PRODUCTION:
                state = "quote_verified" if state == "review" else "seller_only"
            enrolment = {}
            if state == "review" and row.get("settlement") == AGENCY_SETTLEMENT and self.agency_card:
                enrolment["merchant_enrolment"] = self.agency_card.enrolment()
            self._write(
                principal,
                row,
                **enrolment,
                state=state,
                selected=number,
                source=source,
                offers=choices,
                receipt={},
                reason=offer.get("reason") or ("terms_changed" if changed else None),
                expires=iso(self.store.clock() + timedelta(minutes=5)),
            )
        return offer

    def _finish_seller_check(self, principal, row):
        if not self._sync_source(principal, row):
            return
        check = seller_verification.read(self.runtime, row, self.owner(principal))
        if check is None:
            return
        previous = [
            e
            for e in (row.get("seller_history") or [])
            if (e["seller"], e.get("number")) != (check["seller"], check.get("number"))
        ]
        history = [
            *previous,
            {
                k: check[k]
                for k in (
                    "seller",
                    "number",
                    "status",
                    "search_id",
                    "offer_id",
                    "page_total_minor",
                    "page_weight_kg",
                )
                if k in check
            },
        ][-16:]
        self._write(
            principal,
            row,
            seller_check=check,
            seller_history=history,
            state="seller_only",
            reason="public_page_checked",
        )
        if check.get("number") and self._account().get("connected"):
            self._refresh_offer(principal, row, check["number"])

    def _other_original_offers(self, principal, row):
        original = row.get("offers") or []
        chosen = row.get("selected")
        candidates = [offer for number, offer in enumerate(original, 1) if number != chosen][:4]
        if not candidates:
            raise DomainError("FLIGHT_NO_OTHER", 409)
        found = []
        query = sources.query_for(row["source"])
        for old in candidates:
            current = self.runtime.live_flight_provider.reprice(
                query, old["search_id"], old["offer_id"], principal=principal
            )
            fresh = next(
                (
                    offer
                    for offer in current.get("offers", [])
                    if (offer["search_id"], offer["offer_id"])
                    == (old["search_id"], old["offer_id"])
                    and sources.compatible(row["source"], offer)
                ),
                None,
            )
            if fresh:
                found.append(fresh)
        if found:
            self._write(
                principal,
                row,
                state="offers",
                offers=found,
                selected=None,
                alternatives_checked=len(candidates),
                reason=None,
                seller_check=None,
            )
        else:
            self._write(
                principal,
                row,
                state="seller_only",
                alternatives_checked=len(candidates),
                reason="no_verified_alternative",
            )

    def action(self, principal, chat, ident, action, version, number=None, share_seller_page=False, *, preference_pick=False, nonstop_only=False):
        with self.lock:
            row = self._get(ident, self.owner(principal), chat)
            if self._retired(row):
                if action == "status":
                    return self._view(row)
                raise DomainError("FLIGHT_LETSFG_RETIRED", 409)
            if (action == "status" and row["version"] != version and row.get("market")
                    and row["state"] not in PAYMENT_STATES and self.lookups
                    and row.get("provider") in {NUITEE, PRODUCTION}):
                return self._view(row)
            if action in {"fare_price","fare_duration","fare_both"}:
                if row["version"] != version:
                    raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED",409)
                return preferences.compare(self,principal,row,action.removeprefix("fare_"),preference_pick,nonstop_only)
            if action in {"calendar_preview", "calendar_save"}:
                return issued_calendar.act(self, principal, row, action, version)
            if action == "refund_quote":
                if row["version"] != version:
                    raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
                return agency_aftercare.preview(self, principal, row)
            if action == "status" and row.get("cancellation"):
                return agency_cancellation.reconcile(self, principal, row, settle=False)
            if action == "status" and row["state"] in PAYMENT_STATES:
                return self._read_payment(principal, row)
            # Only reprice an option already visible at that version. Any
            # refresh, selection or payment invalidates all earlier positions.
            stable_position = (
                action == "select" and row["state"] in {"searching", "offers"}
                and number is not None and 1 <= number <= row.get("published_counts", {}).get(str(version), 0)
            )
            if ((row["version"] != version and not stable_position)
                    or row["state"] in PAYMENT_STATES or not row.get("active")):
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            if not self._sync_source(principal, row) and not (
                row.get("market") and action == "search" and self._account(row).get("connected")
            ):
                return self._view(row)
            if row.get("market") and action in {"search", "status"} and (
                action == "status" and row["state"] == "searching" or
                action == "search" and row["state"] in {"source", "market_empty", "offers", "seller_only", "review", "quote_verified", "reprice", "card_required", "missing_details"}
            ):
                if not self._account(row).get("connected"):
                    return self._view(row)
                if action == "search":
                    request = market_search.MarketFlightRequest.model_validate(row["market"])
                    self._write(principal, row, **market_search.initial(request, self.store.clock()), state="searching",
                                source=None, seller_check=None, seller_history=[], reason=None)
                self._request_rates(principal, chat, row)
                return self._view(row)
            if row.get("provider") in {NUITEE, PRODUCTION} and action in {"verify_seller", "verify_original"}:
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            if action in {"verify_seller", "verify_original"} and row["state"] in {
                "source",
                "offers",
                "seller_only",
            }:
                if not share_seller_page:
                    raise DomainError("BROWSER_SHARING_REQUIRED", 422)
                choice = number if number is not None else row.get("selected")
                check = seller_verification.begin(
                    self.runtime, principal, row, choice, original=action == "verify_original"
                )
                self._write(
                    principal,
                    row,
                    state="seller_verification",
                    seller_check=check,
                    selected=choice,
                    reason=None,
                )
            elif action == "other_offers" and row["state"] in {"seller_only", "offers"}:
                if row.get("market"):
                    self._write(principal, row, state="offers", selected=None, source=None, seller_check=None, reason=None)
                else:
                    self._other_original_offers(principal, row)
            elif action == "status" and row["state"] == "seller_verification":
                self._finish_seller_check(principal, row)
            elif action == "search" and row["state"] in {
                "source",
                "offers",
                "seller_only",
                "review",
                "card_required",
                "missing_details",
                "reprice",
            }:
                self._search(principal, row)
            elif action == "status" and row["state"] == "searching":
                self._search(principal, row, poll=True)
            elif (
                action == "select"
                and row["state"] in {"offers", "review", "quote_verified", "seller_only", "searching"}
                and number is not None
            ):
                self._refresh_offer(principal, row, number)
            elif action != "status":
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            return self._view(row)

    def _record(self, principal, row, result, *, reread=False):
        state = result["state"]
        fields = {
            "state": state,
            "reason": result.get("reason"),
            "receipt": {k: result[k] for k in PUBLIC_RECEIPT if k in result},
        }
        if state == "completed" and not reread:
            fields.update(state="processing", receipt={})
        elif state == "completed":
            amount = row["offers"][row["selected"] - 1]["total_minor"]
            if not result.get("pnr") or (result.get("currency"), result.get("charged_minor")) != (
                row["source"]["currency"],
                amount,
            ):
                fields.update(
                    state="needs_attention", reason="capture_or_pnr_unverified", receipt={}
                )
        if state == "missing_details":
            fields["required_fields"] = result.get("missing_fields", [])
        if state in {"reprice", "unavailable"}:
            fields.update(
                state="source",
                offers=[],
                selected=None,
                reason=result.get("reason") or "offer_expired_or_changed",
            )
        return self._write(principal, row, **fields)

    def _read_payment(self, principal, row):
        if row.get("settlement") == AGENCY_SETTLEMENT:
            return agency_checkout.reconcile(self, principal, row)
        if row.get("provider") == NUITEE:
            return nuitee_checkout.reconcile(self, principal, row)
        if row["state"] in {"completed", "failed"}:
            return self._view(row)
        offer = row["offers"][row["selected"] - 1]
        try:
            result = self.runtime.live_flight_provider.status(
                row["approval_id"], offer, principal=principal
            )
        except DomainError as error:
            if error.code != "LETSFG_BOOKING_NOT_FOUND":
                raise
            result = {"state": "uncertain", "reason": "check_original_booking"}
        if row["state"] != result["state"] or any(
            row.get("receipt", {}).get(k) != v for k, v in result.items() if k in PUBLIC_RECEIPT
        ):
            self._record(principal, row, result, reread=True)
        return self._view(row)

    def confirm(self, principal, chat, ident, version, amount, currency, passengers, email):
        from .live_provider import LiveApprovedFare
        from .live_fares import LivePassenger, passenger_body

        with self.lock:
            row = self._get(ident, self.owner(principal), chat)
            if self._retired(row):
                raise DomainError("FLIGHT_LETSFG_RETIRED", 409)
            if row.get("provider") == PRODUCTION:
                raise DomainError("FLIGHT_NUITEE_PRODUCTION_PAYMENT_REQUIRED", 409)
            if row.get("provider") == NUITEE:
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            if row["state"] in PAYMENT_STATES:
                return self._read_payment(principal, row)
            if (
                row["state"] != "review"
                or row["version"] != version
                or currency != row["source"]["currency"]
            ):
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            if not self._sync_source(principal, row):
                return self._view(row)
            before = row["version"]
            number = row["selected"]
            offer = self._refresh_offer(principal, row, number)
            if row["version"] != before or offer is None:
                return self._view(row)
            if row["expires"] <= iso(self.store.clock()):
                self._write(
                    principal,
                    row,
                    expires=iso(self.store.clock() + timedelta(minutes=5)),
                    reason="review_expired",
                )
                return self._view(row)
            if not self._payable(row, offer) or amount != offer.get("total_minor"):
                raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
            if len(passengers) != row["source"]["request"]["adults"]:
                raise DomainError("FLIGHT_PASSENGER_DETAILS_REQUIRED", 422)
            try:
                people = [
                    LivePassenger.model_validate(person).model_dump(exclude_none=True)
                    for person in passengers
                ]
                passenger_body(self._offer_query(row, offer), people, email)
            except ValueError:
                raise DomainError("FLIGHT_PASSENGER_DETAILS_REQUIRED", 422) from None
            handle = hashlib.sha256(f"owner-flight/{ident}/{version}".encode()).hexdigest()
            approval = LiveApprovedFare(
                approval_id=handle, query=self._offer_query(row, offer), offer=offer
            )
            self._write(
                principal,
                row,
                state="submitting",
                approval_id=handle,
                approved_minor=amount,
                reason=None,
            )
            try:
                result = self.runtime.live_flight_provider.submit(
                    approval, people, email, principal=principal
                )
            except (DomainError, ValueError):
                # Only the original supplier journal may resolve an attempted submission.
                result = {"state": "uncertain", "reason": "check_original_booking"}
            self._record(principal, row, result)
            if row["state"] in {"processing", "held", "completed"}:
                return self._read_payment(principal, row)
            return self._view(row)
