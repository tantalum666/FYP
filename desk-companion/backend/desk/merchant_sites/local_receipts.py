"""Restore opted-in receipts after natural expiry on a private loopback browser.

This cookie is not a login and carries no order data. Restoring a receipt
requires a fresh, independently authenticated local owner session.
"""

from datetime import timedelta
import hashlib
import os
import re
import secrets

from cryptography.fernet import InvalidToken
from pydantic import Field

from ..calendar import iso
from ..conversation import Conversations
from ..owner_session import local_owner_available
from ..store import DomainError
from . import owner_checkout as ledger

COOKIE = "desk_market_return"
DURATION = timedelta(days=7)


class Choice(ledger.Version):
    retain: bool = Field(strict=True)


def _enabled(runtime, request):
    return (
        not runtime.shared_desk
        and request.url.scheme == "http"
        and local_owner_available(
            request,
            public_origin=os.getenv("DESK_PUBLIC_ORIGIN", ""),
            enabled=os.getenv("DESK_AUTO_OWNER", "1") == "1",
        )
    )


def _browser(runtime, request, *, issue=False):
    # Even a port-scoped browser cookie must match this installation and origin.
    prefix = f"receipt-v1|{request.url.hostname}|{request.url.port}|"
    vault = runtime.access.vault
    sealed = request.cookies.get(COOKIE, "")
    if sealed and len(sealed) < 600:
        try:
            plain = vault.decrypt(sealed)
            if plain.startswith(prefix) and re.fullmatch("[a-f0-9]{64}", plain[len(prefix) :]):
                return sealed, hashlib.sha256(plain.encode()).hexdigest()
        except (InvalidToken, ValueError):
            pass
    if issue:
        plain = prefix + secrets.token_hex(32)
        return vault.encrypt(plain), hashlib.sha256(plain.encode()).hexdigest()
    return None, None


def _expiry(conn, owner):
    return conn.execute("SELECT expires FROM sessions WHERE token_hash=?", (owner,)).fetchone()[0]


def choose(runtime, principal, request, response, ident, choice):
    if not _enabled(runtime, request):
        raise DomainError("LOCAL_OWNER_UNAVAILABLE", 403)
    service = runtime.site_offers
    row = ledger.read(service, principal, ident, choice)
    ledger.require(not row.get("shared_epoch") and row["state"] != "requesting")
    if choice.retain:
        proof, digest = _browser(runtime, request, issue=True)
        with runtime.store.connection() as db:
            runtime.personal_context.require_owner_transaction(db, principal)
            after = _expiry(db, row["editor"])
        row["resume"] = dict(
            digest=digest, after=after, until=iso(runtime.store.clock() + DURATION)
        )
    else:
        row.pop("resume", None)
    public = ledger.save(service, principal, row)
    if choice.retain:
        response.set_cookie(
            COOKIE,
            proof,
            max_age=int(DURATION.total_seconds()),
            path="/api",
            httponly=True,
            samesite="strict",
        )
    return public


def reconnect(runtime, request, session):
    """Only move the ledger row. Old chats, selections, approvals and jobs stay behind."""
    if COOKIE not in request.cookies or not _enabled(runtime, request):
        return
    _, digest = _browser(runtime, request)
    if not digest:
        return
    actor = {"kind": "owner", "session": session}
    owner = Conversations.owner(actor)
    with runtime.store.connection(write=True) as db:
        if runtime.store.settings(db)["hide_private"]:
            return
        runtime.personal_context.require_owner_transaction(db, actor)
        now = iso(runtime.store.clock())
        db.execute(
            """UPDATE site_offer_reviews
               SET owner=?,serial=serial+1,
                   data=json_set(data,'$.editor',?,'$.version',json_extract(data,'$.version')+1,
                       '$.resume.after',?,'$.local_recovered',1)
               WHERE owner<>? AND chat<>'' AND json_extract(data,'$.editor')=owner
                 AND json_extract(data,'$.source')='owner_checkout'
                 AND json_extract(data,'$.shared_epoch') IS NULL
                 AND json_extract(data,'$.epoch')=(SELECT epoch FROM personal_settings WHERE id=1)
                 AND json_extract(data,'$.resume.digest')=?
                 AND json_extract(data,'$.resume.after')<=?
                 AND json_extract(data,'$.resume.until')>?
                 AND NOT EXISTS(SELECT 1 FROM sessions WHERE token_hash=site_offer_reviews.owner AND expires>?)""",
            (owner, owner, _expiry(db, owner), owner, digest, now, now, now),
        )


def revoke(db, owner):
    # Explicit logout revokes the server side, even if a cookie copy survives.
    db.execute(
        """UPDATE site_offer_reviews SET serial=serial+1,data=json_remove(data,'$.resume')
           WHERE owner=? AND json_extract(data,'$.source')='owner_checkout'
             AND json_type(data,'$.resume')='object'""",
        (owner,),
    )
