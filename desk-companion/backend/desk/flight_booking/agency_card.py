"""Charge the classroom agency's own Stripe test merchant for one approved itinerary."""

from contextlib import contextmanager
import re

from ..store import DomainError
from .live_provider import fingerprint, terms
from .nuitee_travellers import travellers


def verified(condition):
    if not condition:
        raise DomainError("FLIGHT_AGENCY_PAYMENT_UNVERIFIED", 502)


def response_data(response):
    if response.status_code == 429 or response.status_code >= 500:
        raise DomainError("FLIGHT_AGENCY_PAYMENT_UNAVAILABLE", 503)
    verified(response.is_success)
    data = response.json()
    verified(isinstance(data, dict))
    return data


def payment_reference(review, version, session, offer, account):
    party = travellers(offer.get("passenger_count", 1))
    return fingerprint(
        [
            review,
            version,
            account,
            session["prebook"],
            session["order_reference"],
            party[0] if len(party) == 1 else party,
            terms(offer),
        ]
    )


class AgencyTestCard:
    """Reuse the enrolled merchant's checked test account and authenticated transport."""

    def __init__(self, merchant):
        self.merchant = merchant
        self._rejected_key = None

    def _profile(self):
        config, keys = self.merchant.config()
        verified(keys["test_secret_key"].startswith(("sk_test_", "rk_test_", "rkcs_test_")))
        # Keep an explicit provider rejection only for this process and this
        # credential. Do not put an API key or its fingerprint on the review.
        return config["stripe_account"], fingerprint(keys["test_secret_key"])

    def account(self):
        return self._profile()[0]

    def unavailable_reason(self):
        """Local check only. The provider still verifies the account before a write."""
        try:
            _, key = self._profile()
        except DomainError:
            return "FLIGHT_TEST_MERCHANT_UNAVAILABLE"
        if self._rejected_key == key:
            return "SHOP_TEST_ENROLMENT_EXPIRED"
        return None

    def enrolment(self):
        return fingerprint(self.account())

    def check_enrolment(self, expected):
        """Check the bound test account before prebooking or recording a payment decision."""
        account, key = self._profile()
        if fingerprint(account) != expected:
            raise DomainError("FLIGHT_TEST_MERCHANT_CHANGED", 409)
        if self._rejected_key == key:
            raise DomainError("SHOP_TEST_ENROLMENT_EXPIRED", 503)
        try:
            with self.merchant.stripe() as (_, enrolled):
                if account != enrolled:
                    raise DomainError("FLIGHT_TEST_MERCHANT_CHANGED", 409)
        except DomainError as error:
            if error.code == "SHOP_TEST_ENROLMENT_EXPIRED":
                self._rejected_key = key
            if error.code in {"SHOP_TEST_ENROLMENT_EXPIRED", "FLIGHT_TEST_MERCHANT_CHANGED"}:
                raise
            raise DomainError("FLIGHT_TEST_MERCHANT_UNAVAILABLE", 503) from None
        return account

    @contextmanager
    def connection(self, session):
        verified(self.account() == session["merchant"])
        with self.merchant.stripe() as (client, account):
            verified(account == session["merchant"])
            yield client

    @staticmethod
    def write(client, path, operation, session, data):
        result = client.post(
            path,
            data=data,
            headers={
                "Idempotency-Key": "fyp-classroom-flight-" + operation + "-" + session["binding"],
            },
        )
        if result.status_code == 402:
            raise DomainError("FLIGHT_AGENCY_CARD_DECLINED", 409)
        return response_data(result)

    def create(self, session, offer):
        with self.connection(session) as client:
            intent = self.write(
                client,
                "payment_intents",
                "create",
                session,
                {
                    "amount": offer["total_minor"],
                    "currency": offer["currency"].lower(),
                    "capture_method": "manual",
                    "metadata[alice_review]": session["binding"],
                    "description": "Alice classroom test flight",
                },
            )
            ident = intent.get("id")
            verified(isinstance(ident, str) and re.fullmatch(r"pi_[A-Za-z0-9]+", ident))
            self.check(intent, ident, session, offer)
            return ident

    @staticmethod
    def check(intent, ident, session, offer):
        verified(
            intent.get("object") == "payment_intent"
            and intent.get("id") == ident
            and intent.get("livemode") is False
            and intent.get("capture_method") == "manual"
            and type(intent.get("amount")) is int
            and intent.get("amount") == offer["total_minor"]
            and intent.get("currency") == offer["currency"].lower()
            and (intent.get("metadata") or {}).get("alice_review") == session["binding"]
        )

    def _payment(self, client, session, offer, *, after_sale=False):
        ident = session["intent"]
        response = client.get("payment_intents/" + ident)
        intent = response_data(response)
        self.check(intent, ident, session, offer)
        status = intent.get("status")
        receipt = {"processor_status": status, "currency": offer["currency"]}
        charge = {}
        if status in {"requires_capture", "succeeded"}:
            charge_id = intent.get("latest_charge")
            verified(isinstance(charge_id, str) and re.fullmatch(r"ch_[A-Za-z0-9]+", charge_id))
            result = client.get("charges/" + charge_id)
            charge = response_data(result)
            card = (charge.get("payment_method_details") or {}).get("card") or {}
            verified(
                charge.get("id") == charge_id
                and charge.get("payment_intent") == ident
                and charge.get("livemode") is False
                and charge.get("paid") is True
                and type(charge.get("amount")) is int
                and charge.get("amount") == offer["total_minor"]
                and charge.get("currency") == intent["currency"]
                and card.get("last4") == "4242"
                and type(charge.get("amount_refunded")) is int
                and 0 <= charge["amount_refunded"] <= (offer["total_minor"] if after_sale else 0)
                and not charge.get("disputed")
            )
            if status == "requires_capture":
                verified(
                    type(intent.get("amount_capturable")) is int
                    and intent.get("amount_capturable") == offer["total_minor"]
                    and charge.get("captured") is False
                )
                receipt["held_minor"] = offer["total_minor"]
            else:
                verified(
                    type(intent.get("amount_received")) is int
                    and type(charge.get("amount_captured")) is int
                    and intent.get("amount_received") == offer["total_minor"]
                    and charge.get("captured") is True
                    and charge.get("amount_captured") == offer["total_minor"]
                )
                receipt["charged_minor"] = offer["total_minor"]
        return receipt, charge

    def read(self, session, offer):
        with self.connection(session) as client:
            receipt, _ = self._payment(client, session, offer)
            return receipt

    def cancellation_refund(self, session, offer, due, *, before_create=None):
        """Read or create only the original traveller test-card refund."""
        verified(type(due) is int and 0 < due <= offer["total_minor"])
        with self.connection(session) as client:
            payment, charge = self._payment(client, session, offer, after_sale=True)
            verified(payment.get("charged_minor") == offer["total_minor"])
            refunds = response_data(
                client.get("refunds", params={"charge": charge["id"], "limit": 100})
            )
            rows = refunds.get("data")
            verified(
                refunds.get("object") == "list"
                and refunds.get("has_more") is False
                and isinstance(rows, list)
            )
            active = [
                r
                for r in rows
                if r.get("status") not in {"failed", "canceled"}
                or (r.get("metadata") or {}).get("alice_cancellation") == session["binding"]
            ]
            verified(len(active) <= 1)
            if not active:
                verified(charge["amount_refunded"] == 0)
                if before_create is None:
                    return {"processor": "unconfirmed"}
                before_create()
                candidate = self.write(
                    client,
                    "refunds",
                    "cancellation-refund",
                    session,
                    {
                        "payment_intent": session["intent"],
                        "amount": due,
                        "metadata[alice_cancellation]": session["binding"],
                    },
                )
            else:
                candidate = active[0]
            refund_id = candidate.get("id")
            verified(isinstance(refund_id, str) and re.fullmatch(r"re_[A-Za-z0-9]+", refund_id))
            refund = response_data(client.get("refunds/" + refund_id))
            verified(
                refund.get("id") == refund_id
                and refund.get("object") == "refund"
                and refund.get("livemode") is not True
                and refund.get("payment_intent") == session["intent"]
                and refund.get("charge") == charge["id"]
                and refund.get("currency") == offer["currency"].lower()
                and type(refund.get("amount")) is int
                and refund["amount"] == due
                and (refund.get("metadata") or {}).get("alice_cancellation") == session["binding"]
            )
            state = refund.get("status")
            verified(state in {"pending", "requires_action", "succeeded", "failed", "canceled"})
            if state != "succeeded":
                return {"processor": state}
            _, final_charge = self._payment(client, session, offer, after_sale=True)
            verified(final_charge["id"] == charge["id"])
            if final_charge["amount_refunded"] != due:
                return {"processor": "pending"}
            return {
                "processor": "succeeded",
                "refunded_minor": due,
                "net_minor": offer["total_minor"] - due,
            }

    def perform(self, operation, session, offer):
        fields = {
            "confirm": {
                "payment_method": "pm_card_visa",
                "return_url": "https://example.com/fyp-sandbox-return",
            },
            "capture": {"amount_to_capture": offer["total_minor"]},
            "cancel": {},
        }
        with self.connection(session) as client:
            self.write(
                client,
                f"payment_intents/{session['intent']}/{operation}",
                operation,
                session,
                fields[operation],
            )
