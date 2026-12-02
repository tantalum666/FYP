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

    def account(self):
        config, keys = self.merchant.config()
        verified(keys["test_secret_key"].startswith(("sk_test_", "rk_test_", "rkcs_test_")))
        return config["stripe_account"]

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
            and intent.get("amount") == offer["total_minor"]
            and intent.get("currency") == offer["currency"].lower()
            and (intent.get("metadata") or {}).get("alice_review") == session["binding"]
        )

    def read(self, session, offer):
        ident = session["intent"]
        with self.connection(session) as client:
            response = client.get("payment_intents/" + ident)
            intent = response_data(response)
            self.check(intent, ident, session, offer)
            status = intent.get("status")
            receipt = {"processor_status": status, "currency": offer["currency"]}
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
                    and charge.get("amount") == offer["total_minor"]
                    and charge.get("currency") == intent["currency"]
                    and card.get("last4") == "4242"
                    and charge.get("amount_refunded") == 0
                    and not charge.get("disputed")
                )
                if status == "requires_capture":
                    verified(
                        intent.get("amount_capturable") == offer["total_minor"]
                        and charge.get("captured") is False
                    )
                    receipt["held_minor"] = offer["total_minor"]
                else:
                    verified(
                        intent.get("amount_received") == offer["total_minor"]
                        and charge.get("captured") is True
                        and charge.get("amount_captured") == offer["total_minor"]
                    )
                    receipt["charged_minor"] = offer["total_minor"]
            return receipt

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
