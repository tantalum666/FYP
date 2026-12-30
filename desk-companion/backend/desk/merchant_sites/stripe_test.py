"""Hosted test Checkout for an explicitly selected price. No retailer, fulfillment or live key."""

from datetime import UTC, date, datetime
import os
from pathlib import Path
import re
import secrets
import string
import tomllib

from ..store import DomainError
from .zinc_guest import pay_url

VERSION = "2026-12-16.endive"
SESSION = re.compile(r"cs_test_[a-zA-Z0-9]{6,220}")
TRIAL_STATES = ("trial_checking", "trial_due", "trial_expired", "trial_paid", "trial_refunded")
MINOR_LIMITS = {"USD": 50, "SGD": 50, "HKD": 400}


def insist(ok):
    if not ok:
        raise DomainError("MARKET_TEST_UNVERIFIED", 409)


def private(path):
    p = Path(path)
    if not (
        p.is_absolute()
        and p.resolve() == p
        and p.is_file()
        and p.stat().st_uid == os.geteuid()
        and not p.stat().st_mode & 0o077
        and p.stat().st_size <= 32768
    ):
        raise ValueError
    return p.read_bytes()


def config(path):
    if not path:
        return None
    try:
        data = tomllib.loads(private(path).decode())["alice-journeys"]
        if not (
            re.fullmatch(r"acct_[A-Za-z0-9]+", data["account_id"])
            and data["test_mode_pub_key"].startswith("pk_test_")
            and data["test_mode_api_key"].startswith(("sk_test_", "rk_test_", "rkcs_test_"))
        ):
            return None
        expiry = min(
            date.fromisoformat(str(data[k]))
            for k in ("test_mode_key_expires_at", "sandbox_expires_at")
        )
        return data["account_id"], data["test_mode_api_key"], expiry
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        return None


def verified_session(obj, row):
    """Never trust a return navigation. Pin the original line, order and currency."""
    amount = row["trial"]["amount"]
    currency = row["selected"]["currency"].lower()
    reference = row["trial_ref"]
    insist(
        SESSION.fullmatch(obj["id"])
        and obj["livemode"] is False
        and obj["object"] == "checkout.session"
        and obj["client_reference_id"] == reference
        and obj["metadata"].get("alice_trial") == reference
        and obj["mode"] == "payment"
        and type(obj["amount_total"]) is int
        and obj["amount_total"] == amount
        and obj["currency"] == currency
        and obj.get("subscription") is None
    )
    return amount, currency


def link(obj):
    url = pay_url(obj["url"])
    from urllib.parse import urlsplit

    insist(urlsplit(url).path.rsplit("/", 1)[-1] == obj["id"])
    return url


def proof(session, line, intent, charge, row):
    amount, currency = verified_session(session, row)
    insist(
        session["status"] == "complete"
        and session["payment_status"] == "paid"
        and line["quantity"] == row["selected"]["units"]
        and type(line["quantity"]) is int
        and line["price"]["unit_amount"] == row["selected"]["unit_minor"]
        and line["amount_total"] == amount
        and line["currency"] == currency
    )
    insist(
        intent["livemode"] is False
        and intent["object"] == "payment_intent"
        and intent["id"] == session["payment_intent"]
        and intent["status"] == "succeeded"
        and intent["metadata"].get("alice_trial") == row["trial_ref"]
        and intent["amount"] == intent["amount_received"] == amount
        and intent["currency"] == currency
    )
    insist(
        charge["livemode"] is False
        and charge["object"] == "charge"
        and charge["id"] == intent["latest_charge"]
        and charge["payment_intent"] == intent["id"]
        and charge["paid"] is True
        and charge["captured"] is True
        and charge["amount"] == charge["amount_captured"] == amount
        and charge["currency"] == currency
        and charge["status"] == "succeeded"
        and charge.get("disputed") is False
    )
    refunded = charge["amount_refunded"]
    insist(
        type(refunded) is int
        and row["trial"].get("refunded", 0) <= refunded <= amount
        and charge["refunded"] is (refunded == amount)
    )
    return {
        "amount": amount,
        "captured": amount,
        "refunded": refunded,
        "reference": row["trial_ref"][-8:].upper(),
    }


class CardTest:
    """Separate enrolment. Never borrow an agency or shopping credential implicitly."""

    def __init__(self, service):
        self.service = service
        self.vault = service.runtime.access.vault
        self.path = os.getenv("DESK_MARKET_STRIPE_TEST_PROFILE")
        self.hook = os.getenv("DESK_MARKET_STRIPE_TEST_WEBHOOK_FILE")

    def available(self, now):
        cfg = config(self.path)
        return bool(
            cfg and now.astimezone(UTC).date() < cfg[2] and datetime.now(UTC).date() < cfg[2]
        )

    def merchant(self):
        import requests
        import stripe

        cfg = config(self.path)
        if not cfg:
            raise DomainError("SITE_DEMO_DISABLED", 409)
        account, key, expiry = cfg
        session = requests.Session()
        session.trust_env = False
        session.max_redirects = 0
        svc = stripe.StripeClient(
            key,
            stripe_version=VERSION,
            max_network_retries=0,
            http_client=stripe.RequestsClient(timeout=(7, 12), session=session),
        )
        insist(svc.v1.accounts.retrieve_current().id == account)
        return svc.v1, account, expiry

    def create(self, account, row, origin, guard):
        # A single tagged synthetic line. No address, listing, chat or owner contact leaves the desk.
        ident = row["trial_ref"]
        offer = row["selected"]
        data = dict(
            mode="payment",
            # Keep the sandbox amount in the currency the owner reviewed.
            adaptive_pricing={"enabled": False},
            client_reference_id=ident,
            metadata={"alice_trial": ident},
            payment_intent_data={"metadata": {"alice_trial": ident}},
            integration_identifier="alice_test_"
            + "".join(secrets.choice(string.ascii_lowercase) for _ in range(8)),
            line_items=[
                dict(
                    quantity=offer["units"],
                    price_data=dict(
                        currency=offer["currency"].lower(),
                        unit_amount=offer["unit_minor"],
                        product_data={
                            "name": "Alice · Test checkout",
                            "description": "Practice only. No retailer order or delivery.",
                        },
                    ),
                )
            ],
            success_url=origin + "/checkout-test-return",
            cancel_url=origin + "/checkout-test-return",
        )
        guard()
        session = account.checkout.sessions.create(
            params=data, options={"idempotency_key": "alice-test-" + ident}
        ).to_dict()
        verified_session(session, row)
        insist(session["status"] == "open" and session["payment_status"] == "unpaid")
        return self.vault.encrypt(session["id"]), link(session)

    def original(self, row):
        api, bound, _ = self.merchant()
        insist(bound == row["trial_store"])
        if not row.get("trial_session"):
            # A lost creation reply permits one narrow read, never a second POST.
            # Require an unambiguous result from the pinned sandbox. Discard unrelated rows.
            stamp = row["opened_at"]
            page = api.checkout.sessions.list(
                params={"created": {"gte": stamp - 30, "lte": stamp + 120}, "limit": 50}
            ).to_dict()
            insist(page["has_more"] is False)
            (found,) = [s for s in page["data"] if s.get("client_reference_id") == row["trial_ref"]]
            verified_session(found, row)
            row["trial_session"] = self.vault.encrypt(found["id"])
        ident = self.vault.decrypt(row["trial_session"])
        insist(SESSION.fullmatch(ident))
        obj = api.checkout.sessions.retrieve(ident).to_dict()
        insist(obj["id"] == ident)
        verified_session(obj, row)
        if obj["status"] in ("open", "expired") and obj["payment_status"] == "unpaid":
            insist("captured" not in row["trial"])
            if obj["status"] == "expired":
                return "trial_expired", row["trial"], None
            return "trial_due", row["trial"], link(obj)
        insist(
            obj["status"] == "complete"
            and obj["payment_status"] == "paid"
            and re.fullmatch(r"pi_[a-zA-Z0-9]+", obj["payment_intent"])
        )
        lines = api.checkout.sessions.line_items.list(ident, params={"limit": 2}).to_dict()
        insist(lines["has_more"] is False)
        (line,) = lines["data"]
        intent = api.payment_intents.retrieve(obj["payment_intent"]).to_dict()
        insist(re.fullmatch(r"ch_[a-zA-Z0-9]+", intent["latest_charge"]))
        charge = api.charges.retrieve(intent["latest_charge"]).to_dict()
        paid = proof(obj, line, intent, charge, row)
        if paid["refunded"]:
            refunds = api.refunds.list(params={"charge": charge["id"], "limit": 100}).to_dict()
            insist(refunds["has_more"] is False)
            approved = [r for r in refunds["data"] if r["status"] == "succeeded"]
            insist(
                len({r["id"] for r in approved}) == len(approved)
                and all(
                    r.get("livemode", False) is False
                    and r["currency"] == charge["currency"]
                    and r["payment_intent"] == intent["id"]
                    and r["charge"] == charge["id"]
                    and type(r["amount"]) is int
                    and r["amount"] > 0
                    for r in approved
                )
                and sum(r["amount"] for r in approved) == paid["refunded"]
            )
        return ("trial_refunded" if paid["refunded"] else "trial_paid"), paid, None
