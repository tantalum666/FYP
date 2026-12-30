"""Retaining a single checkout is not persistent login or a new purchase."""

from datetime import timedelta
import json

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import create_app
from test_buyer_provider import GuestShop, preview
from test_owner_checkout import begin, get, ref, pay
from test_marketplace_orders import harness, SHOPEE
from test_nuitee_card import NOW

URL = "http://127.0.0.1:8832"
PROOF = "desk_market_return_p8832"


def browser(app, base=URL):
    c = TestClient(
        app,
        base_url=base,
        headers={"Origin": base, "X-Desk-Request": "1"},
        client=("127.0.0.1", 50123),
    )
    return c


def connect(c):
    return c.post("/api/session/connect").raise_for_status()


def original(tmp_path, monkeypatch):
    app, _, rt, commerce, _, _ = harness(tmp_path, monkeypatch)
    clock = [NOW]
    rt.store.clock = lambda: clock[0]
    c = browser(app)
    connect(c)
    path, _, item = begin(c)
    item = c.post(path + "/record", json=ref(item) | {"action": "store"}).raise_for_status().json()
    return app, rt, c, clock, path, item, commerce


def retain(c, path, item):
    received = c.post(path + "/retain", json=ref(item) | {"retain": True}).raise_for_status()
    assert (
        "HttpOnly" in received.headers["set-cookie"]
        and "SameSite=strict" in received.headers["set-cookie"]
    )
    assert c.cookies.get(PROOF) and c.cookies.get(PROOF) not in received.text
    row = received.json()
    assert row["retain_until"] and row["id"] == item["id"] and row["version"] > item["version"]
    return row


def test_private_desktop_can_recover_exact_selected_record_only(tmp_path, monkeypatch):
    app, rt, c, clock, path, item, shop = original(tmp_path, monkeypatch)
    assert PROOF not in c.cookies
    _, _, other = begin(c, words="买两个 " + SHOPEE, key="different")
    item = retain(c, path, item)
    with rt.store.connection() as db:
        raw = db.execute(
            "SELECT data FROM site_offer_reviews WHERE id=?", (item["id"],)
        ).fetchone()[0]
        assert c.cookies.get(PROOF) not in raw
    clock[0] += timedelta(hours=9)
    assert c.get("/api/session").status_code == 401
    app = create_app(
        tmp_path / "desk",
        password="fixture",
        scheduler=False,
        connector_configs=(),
        clock=lambda: clock[0],
    )
    different = browser(app)
    connect(different)
    assert get(different, item["id"]).status_code == 404
    same = browser(app)
    same.cookies.update(c.cookies)
    assert get(same, item["id"]).status_code >= 400
    connect(same)
    restored = get(same, item["id"]).raise_for_status().json()["owner_checkout"]
    assert restored["version"] > item["version"] and restored["status"] == "at_store"
    assert restored["retain_until"] == item["retain_until"]
    assert get(same, other["id"]).status_code == 404
    assert same.post(path + "/record", json=pay(item)).status_code == 409
    report = (
        same.post(path + "/record", json=pay(restored, accept_change=True))
        .raise_for_status()
        .json()
    )
    assert report["status"] == "reported"
    clock[0] += timedelta(hours=9)
    connect(same)
    latest = get(same, item["id"]).raise_for_status().json()["owner_checkout"]
    assert latest["report"] == report["report"] and latest["version"] == report["version"] + 1
    assert not shop.posts


def test_restore_a_pending_guest_checkout_never_restores_the_payment_link(tmp_path, monkeypatch):
    monkeypatch.setenv("DESK_ZINC_GUEST_CHECKOUT", "1")
    app, _, rt, shop, _, _ = harness(tmp_path, monkeypatch)
    clock = [NOW]
    rt.store.clock = lambda: clock[0]
    gateway = GuestShop()
    rt.site_offers.guest.api.transport = httpx.MockTransport(gateway.handle)
    c = browser(app)
    connect(c)
    path, _, chosen = begin(c)
    kept = retain(c, path, chosen)
    approval = preview(c, path, kept)
    pending = c.post(path + "/guest/approve", json=approval).raise_for_status().json()
    assert pending["payment_url"] == gateway.pay_url
    clock[0] += timedelta(hours=9)
    connect(c)
    recovered = get(c, chosen["id"]).raise_for_status().json()["owner_checkout"]
    assert recovered["recovered"] and not recovered["can_quote"]
    assert c.post(path + "/guest/approve", json=approval).status_code >= 400
    stale = c.post(path + "/guest/check", json=ref(recovered)).raise_for_status().json()
    assert "payment_url" not in stale and stale["record"]["status"] == "payment_due"
    assert gateway.calls.count("place-order") == 1 and not shop.posts


@pytest.mark.parametrize(
    "case", ["signout", "stop", "privacy", "other_port", "expired", "damaged", "active"]
)
def test_no_fresh_authority_from_browser_proof(tmp_path, monkeypatch, case):
    app, rt, c, clock, path, item, shop = original(tmp_path, monkeypatch)
    chosen = retain(c, path, item)
    old = c.cookies.get(PROOF)
    if case == "signout":
        c.delete("/api/session").raise_for_status()
        assert PROOF not in c.cookies
    if case == "stop":
        stopped = (
            c.post(path + "/retain", json=ref(chosen) | {"retain": False}).raise_for_status().json()
        )
        assert "retain_until" not in stopped
    if case == "privacy":
        with rt.store.connection(write=True) as db:
            db.execute("UPDATE personal_settings SET epoch=epoch+1 WHERE id=1")
    if case != "active":
        clock[0] += timedelta(hours=9, days=8 if case == "expired" else 0)
    port = 8831 if case == "other_port" else 8832
    probe = browser(app, f"http://127.0.0.1:{port}")
    probe.cookies.set(
        f"desk_market_return_p{port}", old + "a" if case == "damaged" else old, path="/api"
    )
    connect(probe)
    assert get(probe, item["id"]).status_code == 404
    assert not shop.posts
    with rt.store.connection() as db:
        observed = json.loads(
            db.execute("SELECT data FROM site_offer_reviews WHERE id=?", (item["id"],)).fetchone()[
                0
            ]
        )
        assert observed["state"] == "at_store" and "report" not in observed
