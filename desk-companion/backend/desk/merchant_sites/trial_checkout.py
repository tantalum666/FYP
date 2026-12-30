"""Owner-approved Stripe test sessions. The browser never supplies an amount to the gateway."""

from datetime import UTC, datetime
import json
from uuid import uuid4
import re

from fastapi import Request
from fastapi.responses import HTMLResponse
from pydantic import Field
from starlette.concurrency import run_in_threadpool

from ..calendar import iso
from ..store import DomainError
from . import owner_checkout as ledger, stripe_test as test
from .guest_checkout import FAULTS
from .marketplace import Listing, TEST_STORE
from .owner_checkout import require


class Approval(ledger.Version):
    conversation_id: str = Field(min_length=1, max_length=128)
    total: int = Field(gt=0, strict=True)
    currency: str = Field(pattern="^(USD|SGD|HKD)$")
    test_checkout: bool = Field(strict=True)


def offer(service, row, listing):
    if (
        not listing
        or not service.card_test.path
        or getattr(service.runtime, "shared_desk", None)
        or row["state"] != "review"
    ):
        return None
    currency = listing["currency"]
    amount = listing.get("total_minor")
    if (
        currency not in test.MINOR_LIMITS
        or type(amount) is not int
        or listing.get("variants")
        or amount < test.MINOR_LIMITS[currency]
        or amount > 99_999_999
        or not service.card_test.available(service.store.clock())
    ):
        return None
    return {"currency": currency, "amount": amount}


def _safe(func, *args):
    import stripe

    try:
        return func(*args)
    except (stripe.StripeError, *FAULTS):
        raise DomainError("MARKET_TEST_UNVERIFIED", 409) from None


def begin(service, principal, ident, decision, origin):
    owner = service.owner(principal)
    row = service._get(ident, owner, decision.conversation_id)
    service._verify(principal, row)
    require(
        row["source"] == TEST_STORE
        and row["state"] == "review"
        and row["version"] == decision.version
        and row["task_id"] == decision.task_id
        and decision.test_checkout
        and not row.get("reference")
    )
    view = service._view(row)
    require(
        view["state"] == "review"
        and view.get("trial_offer")
        == {"currency": decision.currency, "amount": decision.total, "task_id": decision.task_id}
    )
    listing = view["listing"]
    item = Listing.from_offer(row["selected"])
    require(
        item.identity == decision.item
        and item.url == listing["url"]
        and decision.units == row["selected"]["units"]
        and item.currency == decision.currency
        and decision.units * listing["unit_minor"] == decision.total
    )
    adapter = service.card_test
    api, account, expiry = _safe(adapter.merchant)
    trial = {
        "selected": {
            **row["selected"],
            "currency": decision.currency,
            "unit_minor": listing["unit_minor"],
            "total_minor": decision.total,
            "title": listing["title"],
            "seller": listing.get("seller", ""),
        },
        **{k: row[k] for k in ("id", "epoch", "expires", "task_id", "_serial")},
        "editor": owner,
        "version": row["version"] + 1,
        "opened_at": int(service.store.clock().timestamp()),
        "source": ledger.SOURCE,
        "state": "trial_checking",
        "trial": {"amount": decision.total},
        "trial_ref": uuid4().hex,
        "trial_store": account,
    }
    # The enrolled local merchant is deliberately distinct from real seller handoffs.
    with service.store.connection(write=True) as db:
        service._same_scope(db, principal, trial)
        require(row["expires"] > iso(service.store.clock()))
        duplicate = db.execute(
            """SELECT 1 FROM site_offer_reviews WHERE owner=? AND chat<>''
            AND json_extract(data,'$.state') IN ('trial_checking','trial_due')
            AND json_extract(data,'$.epoch')=? AND json_extract(data,'$.selected.site')=?
            AND json_extract(data,'$.selected.market')=? AND json_extract(data,'$.selected.item_code')=? LIMIT 1""",
            (owner, row["epoch"], item.site, item.market, item.code),
        ).fetchone()
        require(not duplicate, "MARKET_ALREADY_OPEN")
        service._write_row(db, trial)

    def guard():
        latest = service._get(ident, owner, decision.conversation_id)
        service._verify(principal, latest)
        require(
            latest["version"] == trial["version"]
            and latest["_serial"] == trial["_serial"]
            and latest["expires"] > iso(service.store.clock())
            and datetime.now(UTC).date() < expiry
            and service.store.clock().astimezone(UTC).date() < expiry
        )

    try:
        sealed, url = _safe(adapter.create, api, trial, origin, guard)
    except DomainError:
        # The session might have been made. The original signed event may still arrive.
        guard()
        return {"record": ledger.public(trial, owner)}
    trial.update(state="trial_due", trial_session=sealed)
    return {"record": ledger.save(service, principal, trial), "payment_url": url}


def check(service, principal, ident, decision):
    row = ledger.read(service, principal, ident, decision)
    require(row["state"] in test.TRIAL_STATES, "MARKET_NO_PAYMENT_REFERENCE")
    state, amounts, url = _safe(service.card_test.original, row)
    row.update(state=state, trial=amounts)
    if not service.card_test.available(service.store.clock()):
        url = None
    return {"record": ledger.save(service, principal, row), **({"payment_url": url} if url else {})}


def reconcile(service, session):
    """A signed notification only identifies an existing local claim. Read Stripe again."""
    ref = session.get("client_reference_id")
    if not isinstance(ref, str) or not re.fullmatch(r"[a-f0-9]{32}", ref):
        return
    with service.store.connection() as db:
        result = db.execute(
            """SELECT data,serial FROM site_offer_reviews WHERE chat<>''
            AND json_extract(data,'$.source')='owner_checkout' AND json_extract(data,'$.trial_ref')=?
            AND json_extract(data,'$.epoch')=(SELECT epoch FROM personal_settings WHERE id=1)""",
            (ref,),
        ).fetchone()
    if not result:
        return
    row = dict(json.loads(result["data"]), _serial=result["serial"])
    test.verified_session(session, row)
    if not row.get("trial_session"):
        row["trial_session"] = service.card_test.vault.encrypt(session["id"])
    else:
        require(service.card_test.vault.decrypt(row["trial_session"]) == session["id"])
    state, amounts, _ = _safe(service.card_test.original, row)
    if (state, amounts) == (row["state"], row["trial"]):
        return
    row.update(
        state=state,
        trial=amounts,
        version=row["version"] + 1,
        updated_at=iso(service.store.clock()),
    )
    with service.store.connection(write=True) as db:
        require(
            db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]
            == row["epoch"]
        )
        service._write_row(db, row)


def routes(app, service):
    @app.get("/checkout-test-return", include_in_schema=False)
    def returned():
        return HTMLResponse(
            '<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            "<title>Alice · 测试收银台</title><style>body{font:18px/1.6 system-ui;max-width:32em;margin:12vh auto;padding:24px;background:#12212e;color:#f4f7fa}a{color:#a2d8c2}</style>"
            "<h1>请回 Alice 核对结果</h1><p>这次操作仅用于测试。返回原来的 Alice 标签页，或从「购买记录」查回原单。付款结果以测试商户回执为准。</p>"
            '<p lang="en">Return to Alice to verify the test payment in Purchases. This page does not confirm a charge.</p>'
            '<a href="/?page=assistant&amp;conversation=open">打开 Alice · Open Alice</a></html>',
            headers={
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
            },
        )

    if not service.card_test.hook:
        return

    @app.post("/integrations/market-test-events", include_in_schema=False)
    async def receive(request: Request):
        import stripe

        try:
            raw = bytearray()
            async for part in request.stream():
                if len(raw) + len(part) > 131072:
                    raise ValueError
                raw.extend(part)
            secret = test.private(service.card_test.hook).decode().strip()
            if not secret.startswith("whsec_"):
                raise ValueError
            event = stripe.Webhook.construct_event(
                bytes(raw), request.headers.get("stripe-signature", ""), secret
            ).to_dict()
            if event["livemode"] is not False:
                raise ValueError
        except (ValueError, OSError, KeyError, stripe.StripeError):
            raise DomainError("TEST_EVENT_REJECTED", 400) from None
        if event["type"] in {
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
            "checkout.session.async_payment_failed",
            "checkout.session.expired",
        }:
            await run_in_threadpool(reconcile, service, event["data"]["object"])
        return {"received": True}
