"""Sandbox-only hotel review, one approved Stripe intent and durable booking recovery."""

from datetime import timedelta
import re

import httpx

from .calendar import iso
from .commerce_review import ChatReviews
from .flight_booking.live_fares import minor_amount
from .flight_booking.nuitee_sandbox import valid_keys
from .hotel_rates import supplier_error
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


class HotelCheckouts(ChatReviews):
    enabled = True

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

    def attach(self, principal, chat, key, query, account_version, options):
        self.card.require_account(account_version)
        row = self.insert(
            {"stay": {k: v for k, v in query.model_dump(mode="json").items() if k in {"checkin", "checkout", "adults"}},
             "options": options, "account_version": account_version,
             "city": query.city, "nationality": query.nationality},
            f"test-hotel/{self.owner(principal)}/{chat.id}/{key}", principal, chat, state="offers",
        )
        return self._view(row)

    def _view(self, row):
        return {
            "id": row["id"], "version": row["version"], "state": row["state"],
            "stay": row["stay"], "currency": "HKD", "city": row.get("city"),
            "options": [
                {"number": i, "name": option["name"], "amount_minor": option["amount_minor"]}
                for i, option in enumerate(row["options"], start=1)
            ],
            **{k: row[k] for k in ("quote", "receipt") if k in row},
        }

    def view(self, principal, chat, ident):
        return self._view(self._get(ident, self.owner(principal), chat))

    def _write(self, principal, row, **changes):
        with self.store.connection(write=True) as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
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

    def select(self, principal, chat, ident, version, number, nationality=None):
        with self.lock:
            row = self._get(ident, self.owner(principal), chat)
            if row["version"] != version or row["state"] not in {"offers", "review"}:
                raise DomainError("HOTEL_REVIEW_CHANGED", 409)
            if not 1 <= number <= len(row["options"]):
                raise DomainError("HOTEL_REVIEW_CHANGED", 409)
            known_nationality = row.get("nationality")
            if nationality and known_nationality and nationality != known_nationality:
                raise DomainError("HOTEL_REVIEW_CHANGED", 409)
            if not nationality and row.get("selected") == number and row.get("expires", "") > iso(self.store.clock()):
                return self._view(row)
            nationality = known_nationality or nationality
            option = row["options"][number - 1]
            if nationality and not known_nationality:
                # Older cards did not retain nationality. Requote for the traveller's
                # explicit input, so the previous price never authorizes the new stay terms.
                option = self._refresh_option(row, nationality, option)
                response = self._prebook(row, option)
            else:
                try:
                    response = self._prebook(row, option)
                except DomainError as error:
                    if error.code != "HOTEL_RATE_UNAVAILABLE":
                        raise
                    refreshed = self._refresh_option(row, nationality, option)
                    if refreshed["offer"] == option["offer"]:
                        raise
                    option = refreshed
                    response = self._prebook(row, option)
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
            policy = rate.get("cancellationPolicies")
            cancellation = policy.get("refundableTag") if isinstance(policy, dict) else None
            review = {
                "name": option["name"], "amount_minor": amount, "currency": "HKD",
                "room": room[:160],
                "refundable_tag": cancellation[:10] if isinstance(cancellation, str) else "",
            }
            if self.card.intent(session, {"total_minor": amount, "currency": "HKD"})["status"] != "requires_payment_method":
                raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
            options = list(row["options"])
            options[number - 1] = option
            self._write(principal, row, selected=number, quote=review, state="review",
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
            or result.get("adults") != row["stay"]["adults"]
            or result.get("currency") != "HKD"
            or minor_amount(result.get("price")) != row["approved"]
        ):
            raise DomainError("HOTEL_CHECKOUT_UNVERIFIED", 502)
        confirmation = result.get("hotelConfirmationCode")
        if result.get("status") != "CONFIRMED" or not isinstance(confirmation, str) or not confirmation.strip():
            return None, False
        paid = result.get("paymentStatus") == "succeeded" and self._intent(row)["status"] == "succeeded"
        receipt = {"booking_id": row["booking_id"], "confirmation": confirmation[:120], "paid": paid}
        return receipt, paid

    def status(self, principal, chat, ident):
        with self.lock:
            row = self._get(ident, self.owner(principal), chat)
            if row["state"] not in {"card_pending", "submitting", "confirmed"}:
                return self._view(row)
            if row["state"] == "card_pending":
                if self._intent(row)["status"] not in {"requires_capture", "succeeded"}:
                    return self._view(row)
                # Commit this claim before the supplier call. Status on a restarted
                # desk only reads the original reference, never submits it again.
                self._write(principal, row, state="submitting", reference="alice-hotel-" + ident)
                try:
                    booking = self._book(row)
                except DomainError:
                    return self._view(row)
                self._write(principal, row, booking_id=booking)
            try:
                if not row.get("booking_id") and (booking := self._locate_booking(row)):
                    self._write(principal, row, booking_id=booking)
                if row.get("booking_id"):
                    receipt, paid = self._read_booking(row)
                    if receipt:
                        self._write(principal, row, receipt=receipt, state="completed" if paid else "confirmed")
            except DomainError:
                return self._view(row)
            return self._view(row)
