"""Sandbox-only hotel review, one approved Stripe intent and durable booking recovery."""

from datetime import datetime, timedelta
import re

import httpx

from .calendar import iso
from .commerce_review import ChatReviews
from .flight_booking.live_fares import minor_amount
from .flight_booking.nuitee_sandbox import matches_payment, valid_keys
from .hotel_rates import room_details, supplier_error
from .recall import zone_of
from .store import DomainError


BOOK = "https://book.liteapi.travel/v3.0/"
REFERENCE_TAG = "ALICE_HOTEL_REVIEW"
REVIEW_LIFETIME = timedelta(minutes=15)


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", value):
        raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
    return value


def sandbox_marker(value):
    return value is True or (type(value) is int and value == 1)


def cancellation_fees(rate):
    policy = rate.get("cancellationPolicies")
    entries = policy.get("cancelPolicyInfos") if isinstance(policy, dict) else None
    if not isinstance(entries, list):
        return []
    fees = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("type") != "amount" or entry.get("currency") != "HKD":
            continue
        try:
            at = datetime.strptime(entry["cancelTime"], "%Y-%m-%d %H:%M:%S")
            zone = entry.get("timezone")
            value = minor_amount(entry.get("amount"))
        except (TypeError, ValueError, KeyError):
            continue
        if value is not None and isinstance(zone, str) and re.fullmatch(r"[A-Za-z0-9_+-][A-Za-z0-9_+:/.-]{0,49}", zone):
            fees.append({"at": at.isoformat(timespec="minutes"), "timezone": zone, "amount_minor": value})
    return fees


class HotelCheckouts(ChatReviews):
    enabled = True
    follow_approval = "$.recovery_epoch"
    follow_requires_proactivity = False
    follow_states = ("card_pending", "submitting", "confirmed")

    def __init__(self, runtime):
        super().__init__(runtime, "HOTEL")
        self.card = runtime.live_flight_checkouts.nuitee
        self.transport = None

    def _supplier(self, row, method, path, **params):
        self.card.require_account(row["account_version"])
        if not valid_keys(self.card.keys):
            raise DomainError("HOTEL_SANDBOX_REQUIRED", 409)
        try:
            with httpx.Client(base_url=BOOK, headers={"X-API-Key": self.card.keys["private"]},
                              timeout=24, trust_env=False, follow_redirects=False, transport=self.transport) as client:
                response = client.request(method, path, **params)
                data = response.json()
                if path == "rates/prebook" and supplier_error(data) in {2001, 4012, 4020}:
                    raise DomainError("HOTEL_RATE_UNAVAILABLE", 409)
                response.raise_for_status()
        except (httpx.HTTPError, ValueError):
            raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502) from None
        if not isinstance(data, dict) or "data" not in data:
            raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
        return data

    @staticmethod
    def _record(response):
        row = response["data"]
        if isinstance(row, list) and len(row) == 1:
            row = row[0]
        if not isinstance(row, dict):
            raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
        return row

    def attach(self, principal, chat, key, query, account_version, options, *, validate_source=None):
        self.card.require_account(account_version)
        row = self.insert(
            {"stay": {k: v for k, v in query.model_dump(mode="json").items() if k in {"checkin", "checkout", "adults"}},
             "options": options, "account_version": account_version,
             "city": query.city, "nationality": query.nationality},
            f"test-hotel/{self.owner(principal)}/{chat.id}/{key}", principal, chat, state="offers",
            validate_source=validate_source,
        )
        return self._view(row)

    def _view(self, row):
        unavailable = row.get("withdrawn", [])
        options = [
            {"number": i, **({"withdrawn": True} if i in unavailable else {}),
             **{k: option[k] for k in ("name", "amount_minor", "room", "board", "refundable_tag")
                             if k in option}}
            for i, option in enumerate(row["options"], start=1)
        ]
        return {
            "id": row["id"], "version": row["version"], "state": row["state"],
            "stay": row["stay"], "currency": "HKD", "city": row.get("city"),
            "options": sorted(options, key=lambda option: option["amount_minor"]),
            **{k: row[k] for k in ("quote", "receipt", "selected", "expires", "unavailable_option", "reason")
               if row.get(k) is not None},
        }

    def view(self, principal, chat, ident):
        return self._view(self._get(ident, self.owner(principal), chat))

    def pending_reviews(self, db, chat, now, limit):
        records = db.execute(
            """SELECT id, json_extract(data, '$.quote.name') AS name,
                      json_extract(data, '$.quote.amount_minor') AS amount,
                      json_extract(data, '$.quote.previous_minor') AS previous,
                      json_extract(data, '$.stay.checkin') AS checkin
                 FROM sandbox_hotel_checkouts
                WHERE owner=? AND chat=? AND json_extract(data,'$.task_id') IS ?
                  AND json_extract(data,'$.state')='review'
                  AND json_extract(data,'$.expires')>?
                  AND json_extract(data,'$.account_version')=?
                ORDER BY rowid DESC LIMIT ?""",
            (chat.owner, chat.id, chat.task_id, iso(now), self.card.account().get("version"), limit + 1),
        ).fetchall()
        return records[:limit], len(records) > limit

    def _write(self, principal, row, *, guard=None, **changes):
        with self.store.connection(write=True) as db:
            if principal is not None:
                self.runtime.personal_context.require_owner_transaction(db, principal)
            elif "_follow" not in row:
                raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
            if guard:
                guard(db)
            if changes.get("state") == "card_pending":
                changes["recovery_epoch"] = db.execute(
                    "SELECT epoch FROM personal_settings WHERE id=1"
                ).fetchone()[0]
                changes["next_read"] = self.store.clock().timestamp() + 30
            row.update(changes)
            row["version"] += 1
            self._write_row(db, row)

    def _session(self, row):
        return self.card.unseal(row["payment_session"])

    def _prebook(self, row, option):
        return self._supplier(row, "POST", "rates/prebook", json={
            "offerId": option["offer"], "usePaymentSdk": True,
        })

    def _refresh_option(self, row, nationality, option):
        if not nationality:
            raise DomainError("HOTEL_REFRESH_NATIONALITY_REQUIRED", 409)
        self.card.require_account(row["account_version"])
        return self.runtime.hotel_rates.refresh_option(
            self.card.keys, row["stay"], nationality, option,
        )

    def _editable(self, principal, chat, ident, version, number):
        row = self._get(ident, self.owner(principal), chat)
        if (row["version"] != version or row["state"] not in {"offers", "review"}
                or row.get("approved") is not None or not 1 <= number <= len(row["options"])):
            raise DomainError("HOTEL_REVIEW_CHANGED", 409)
        return row

    def change_dates(self, principal, chat, ident, version, number, checkin, checkout):
        today = self.store.clock().astimezone(zone_of(self.runtime)).date()
        if checkin < today or not 1 <= (checkout - checkin).days <= 30:
            raise DomainError("HOTEL_INVALID_DATES", 422)
        with self.lock:
            row = self._editable(principal, chat, ident, version, number)
            if not row.get("nationality"):
                raise DomainError("HOTEL_REFRESH_NATIONALITY_REQUIRED", 409)
            self.card.require_account(row["account_version"])
            stay = {**row["stay"], "checkin": checkin.isoformat(), "checkout": checkout.isoformat()}
            options = self.runtime.hotel_rates.property_rates(
                self.card.keys, stay, row["nationality"], row["options"][number - 1],
            )
            # A changed stay has no approved price. Discard the unused prebook
            # and require selection and confirmation against the new version.
            self._write(principal, row, state="offers", stay=stay, options=options, withdrawn=[], reason=None,
                        selected=None, expires=None, quote=None, payment_session=None, unavailable_option=None)
            return self._view(row)

    def _prebook_current(self, row, option, nationality):
        if not row.get("nationality") and nationality:
            # Reprice old records only after the buyer supplies the missing detail.
            current = self._refresh_option(row, nationality, option)
            return current, self._prebook(row, current)
        try:
            return option, self._prebook(row, option)
        except DomainError as error:
            if error.code != "HOTEL_RATE_UNAVAILABLE":
                raise
            fresh = self._refresh_option(row, nationality, option)
            if fresh["offer"] == option["offer"]:
                raise
            return fresh, self._prebook(row, fresh)

    def select(self, principal, chat, ident, version, number, nationality=None, *,
               watched_rate=None, ceiling=None, guard=None):
        with self.lock:
            row = self._editable(principal, chat, ident, version, number)
            known_nationality = row.get("nationality")
            if nationality and known_nationality and nationality != known_nationality:
                raise DomainError("HOTEL_REVIEW_CHANGED", 409)
            if watched_rate is None and not nationality and row.get("selected") == number and row.get("expires", "") > iso(self.store.clock()):
                return self._view(row)
            nationality = known_nationality or nationality
            option = row["options"][number - 1]
            try:
                if watched_rate is not None:
                    if (not guard or type(ceiling) is not int or row["selected"] != number or
                            any(watched_rate.get(k) != option.get(k) for k in ("hotel", "room", "board", "refundable_tag"))):
                        raise DomainError("HOTEL_REVIEW_CHANGED", 409)
                    guard()
                    option, response = watched_rate, self._prebook(row, watched_rate)
                else:
                    option, response = self._prebook_current(row, option, nationality)
            except DomainError as error:
                if watched_rate is not None or error.code != "HOTEL_RATE_UNAVAILABLE":
                    raise
                self._write(principal, row, state="offers", unavailable_option=number,
                            withdrawn=sorted(set(row.get("withdrawn", ())) | {number}), reason=None,
                            selected=None, expires=None, quote=None, payment_session=None,
                            nationality=nationality)
                return self._view(row)
            prebook = self._record(response)
            amount = minor_amount(prebook.get("price"))
            if (
                not sandbox_marker(response.get("sandbox"))
                or prebook.get("offerId") != option["offer"]
                or prebook.get("hotelId") != option["hotel"]
                or prebook.get("checkin") != row["stay"]["checkin"]
                or prebook.get("checkout") != row["stay"]["checkout"]
                or prebook.get("currency") != "HKD"
                or not amount
            ):
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            if ceiling is not None and amount > ceiling:
                raise DomainError("PRICE_WATCH_ABOVE_TARGET", 409)
            secret = prebook.get("secretKey")
            if not isinstance(secret, str) or not re.fullmatch(r"pi_[A-Za-z0-9]+_secret_[A-Za-z0-9]+", secret):
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            session = {
                "prebook": safe_id(prebook.get("prebookId")),
                "transaction": safe_id(prebook.get("transactionId")),
                "secret": secret, "account": row["account_version"],
            }
            room_types = prebook.get("roomTypes")
            if not isinstance(room_types, list) or len(room_types) != 1 or not isinstance(room_types[0], dict):
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            rates = room_types[0].get("rates")
            if not isinstance(rates, list) or len(rates) != 1 or not isinstance(rates[0], dict):
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            rate = rates[0]
            room = rate.get("name", "")
            if not isinstance(room, str) or not room.strip():
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            details = room_details(room_types[0])
            if any(option.get(k) and details.get(k) != option[k] for k in ("room", "board", "refundable_tag")):
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            review = {
                "name": option["name"], "amount_minor": amount, "currency": "HKD",
                "refundable_tag": "", **details, "cancellation_fees": cancellation_fees(rate),
            }
            previous_price = row["options"][number - 1]["amount_minor"]
            if previous_price != amount:
                review["previous_minor"] = previous_price
            if self.card.intent(session, {"total_minor": amount, "currency": "HKD"})["status"] != "requires_payment_method":
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            options = list(row["options"])
            options[number - 1] = option
            self._write(principal, row, guard=guard, selected=number, quote=review, state="review", unavailable_option=None,
                        withdrawn=[n for n in row.get("withdrawn", ()) if n != number], reason=None,
                        options=options, nationality=nationality,
                        expires=iso(self.store.clock() + REVIEW_LIFETIME), payment_session=self.card.seal(session))
            return self._view(row)

    def _intent(self, row):
        quote = row["quote"]
        return self.card.intent(self._session(row), {"total_minor": quote["amount_minor"], "currency": "HKD"})

    def start_payment(self, principal, chat, ident, decision):
        with self.lock:
            row = self._get(ident, self.owner(principal), chat)
            if (
                row["version"] != decision.version
                or row["state"] not in {"review", "card_pending"}
                or decision.amount_minor != row["quote"]["amount_minor"]
                or row["expires"] <= iso(self.store.clock())
            ):
                raise DomainError("HOTEL_REVIEW_CHANGED", 409)
            if self._intent(row)["status"] != "requires_payment_method":
                return {"view": self._view(row)}
            if row["state"] == "review":
                self._write(principal, row, state="card_pending", approved=decision.amount_minor)
            session = self._session(row)
            return {"view": self._view(row), "card": {
                "publishable_key": self.card.keys["public"], "client_secret": session["secret"],
            }}

    def _book(self, row):
        session = self._session(row)
        guests = [
            {"firstName": name, "lastName": "Fixture", "email": "fyp.hotel.test@example.com", "occupancyNumber": 1}
            for name in ("Alice", "Robin", "Morgan", "Sam", "Avery", "Jamie", "Wren", "Casey")[:row["stay"]["adults"]]
        ]
        response = self._supplier(row, "POST", "rates/book", json={
            "prebookId": session["prebook"],
            "holder": {k: guests[0][k] for k in ("firstName", "lastName", "email")},
            "guests": guests,
            "payment": {"method": "TRANSACTION_ID", "transactionId": session["transaction"]},
            "clientReference": row["reference"],
            "customTags": {REFERENCE_TAG: row["reference"]},
        })
        return safe_id(self._record(response).get("bookingId"))

    def _locate_booking(self, row):
        response = self._supplier(row, "GET", "bookings/", params={
            "sandbox": "1", "customTags": f"{REFERENCE_TAG}:{row['reference']}",
        })
        matches = [
            r for r in response["data"]
            if isinstance(r, dict) and r.get("clientReference") == row["reference"]
        ] if isinstance(response["data"], list) else []
        return safe_id(matches[0].get("bookingId")) if len(matches) == 1 else None

    def _read_booking(self, row):
        result = self._record(self._supplier(row, "GET", "bookings/" + safe_id(row["booking_id"])))
        option = row["options"][row["selected"] - 1]
        if (
            not sandbox_marker(result.get("sandbox"))
            or result.get("bookingId") != row["booking_id"]
            or result.get("clientReference") != row["reference"]
            or result.get("prebookId") != self._session(row)["prebook"]
            or result.get("hotelId") != option["hotel"]
            or result.get("checkin") != row["stay"]["checkin"]
            or result.get("checkout") != row["stay"]["checkout"]
            or type(result.get("adults")) is not int
            or result.get("adults") != row["stay"]["adults"]
            or result.get("currency") != "HKD"
            or type(row["approved"]) is not int
            or row["quote"].get("amount_minor") != row["approved"]
            or minor_amount(result.get("price")) != row["approved"]
        ):
            raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
        confirmation = result.get("hotelConfirmationCode")
        if result.get("status") != "CONFIRMED" or not isinstance(confirmation, str) or not confirmation.strip():
            return None, False
        receipt = {"booking_id": row["booking_id"], "confirmation": confirmation[:120], "paid": False}
        if result.get("paymentStatus") == "succeeded":
            intent = self._intent(row)
            if intent["status"] == "succeeded" and matches_payment(intent, row["approved"]):
                # The publishable-key view may omit amount_received. The intent
                # amount and currency were checked independently in _intent.
                receipt["paid"] = True
                if "amount_received" in intent:
                    receipt["amount_received_minor"] = intent["amount_received"]
        return receipt, receipt["paid"]

    def verify_booking(self, row):
        """Read a submitted reservation without advancing a payment or booking."""
        if not row.get("reference") or not row.get("approved"):
            return None
        booking_id = row.get("booking_id") or self._locate_booking(row)
        if not booking_id:
            return None
        receipt, _ = self._read_booking({**row, "booking_id": booking_id})
        return receipt

    def status(self, principal, chat, ident):
        with self.lock:
            row = self._get(ident, self.owner(principal), chat)
            return self._advance(principal, row)

    def read(self, ident, owner, chat, *, following=False):
        with self.lock:
            row = self._read_row(ident, owner, chat, following)
            if not row or not following:
                return self._view(row) if row else None
            now = self.store.clock()
            if row["state"] not in self.follow_states or (row.get("next_read") or 0) > now.timestamp():
                return None
            # Only a confirmed on-screen decision can enter recovery. Internal
            # scheduling changes are distinct from versions the buyer approved.
            if (row["_follow"][2][-1] != row.get("recovery_epoch")
                    or row["state"] == "card_pending" and row["expires"] <= iso(now)):
                row["next_read"] = None
                self._save(row)
                return None
            attempt = row.get("read_attempt", 0) + 1
            row["read_attempt"] = attempt
            row["next_read"] = (
                now.timestamp() + min(15 * 2 ** (attempt - 1), 300) if attempt < 10 else None
            )
            self._save(row)
            try:
                return self._advance(None, row)
            except DomainError as error:
                if error.code in {"COMMERCE_FOLLOW_SCOPE_CHANGED", "HOTEL_REVIEW_CHANGED"}:
                    raise
                return None

    def _advance(self, principal, row):
        if row["state"] not in self.follow_states:
            return self._view(row)
        if row["state"] == "card_pending":
            intent = self._intent(row)
            status = intent["status"]
            if (status == "canceled" or (
                principal is not None and status == "requires_payment_method"
                and row["expires"] <= iso(self.store.clock())
            )):
                # Release only a definitively unfunded review. An uncertain or
                # processing intent stays bound to its original payment session.
                self._write(principal, row, state="offers", selected=None, quote=None, expires=None,
                            reason="unpaid_review_closed", approved=None, next_read=None, read_attempt=0,
                            payment_session=None, recovery_epoch=None)
                return self._view(row)
            if status not in {"requires_capture", "succeeded"}:
                # A failed browser hand-off is not proof the intent is unfunded.
                # Only a direct check can offer the same payment method again.
                if principal is not None and status == "requires_payment_method":
                    return {**self._view(row), "can_retry_test_card": True}
                return self._view(row)
            if (type(row.get("approved")) is not int or row["approved"] != row["quote"]["amount_minor"]
                    or not matches_payment(intent, row["approved"])):
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            # Persist the only submission claim before the request. A lost
            # acknowledgement can then be reconciled by reference after restart.
            self._write(principal, row, state="submitting", reference="alice-hotel-" + row["id"],
                        purchase_at=iso(self.store.clock()))
            try:
                booking = self._book(row)
            except DomainError:
                return self._view(row)
            self._write(principal, row, booking_id=booking)
        try:
            receipt = self.verify_booking(row)
        except DomainError:
            return self._view(row)
        if receipt and receipt != row.get("receipt"):
            self._write(principal, row, booking_id=receipt["booking_id"], receipt=receipt,
                        state="completed" if receipt["paid"] else "confirmed")
        return self._view(row)
