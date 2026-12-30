"""Use a fictional PMS boundary. No production hostname, customer details or card."""

from copy import deepcopy
import json
import httpx
import pytest
from datetime import UTC, datetime

from desk.merchant_sites.mews_demo import MewsDemo, DEMO_URL
from desk.merchant_sites.request import SiteQuery
from desk.store import DomainError


@pytest.fixture
def sample(tmp_path, monkeypatch):
    path = tmp_path / "test-hotel.json"
    profile = {
        k: f"00000000-0000-0000-0000-{i:012d}"
        for i, k in enumerate(("service", "rate", "guest", "enterprise", "adult", "room"), 1)
    }
    room = profile.pop("room")
    profile.update(
        sandbox=True,
        timezone="Europe/Budapest",
        rooms={room: "One Test Room"},
        ClientToken="x" * 40,
        AccessToken="z" * 40,
    )
    path.write_text(json.dumps(profile))
    path.chmod(0o600)
    monkeypatch.setenv("DESK_MEWS_DEMO_FILE", str(path))
    adapter = MewsDemo()
    query = SiteQuery(checkin="2030-03-30", checkout="2030-04-01", adults=2, test_only=True)
    p = adapter.params(profile, query, room)
    proof = dict(
        Id="00000000-0000-0000-0000-000000000007",
        Number="2341",
        State="Confirmed",
        AccountId=profile["guest"],
        AccountType="Customer",
        ChannelNumber="a" * 32,
        ServiceId=profile["service"],
        RateId=profile["rate"],
        RequestedResourceCategoryId=room,
        ScheduledStartUtc=p["StartUtc"],
        ScheduledEndUtc=p["EndUtc"],
        PersonCounts=p["PersonCounts"],
    )
    bill = [
        dict(
            Id=str(i),
            AccountId=profile["guest"],
            ServiceOrderId=proof["Id"],
            EnterpriseId=profile["enterprise"],
            ServiceId=profile["service"],
            AccountingState="Open",
            Type=k,
            Amount=dict(Currency="GBP", GrossValue=n),
        )
        for i, (k, n) in enumerate([("SpaceOrder", 110), ("SpaceOrder", 110), ("CityTax", 3.6)])
    ]
    calls = []

    def handle(request):
        assert request.method == "POST" and str(request.url).startswith(DEMO_URL)
        body = json.loads(request.content)
        assert body["ClientToken"] == profile["ClientToken"]
        op = str(request.url).removeprefix(DEMO_URL)
        calls.append(op)

        def ok(**response):
            return httpx.Response(200, json=response)

        if op.startswith("services/getAvailability/"):
            assert body["FirstTimeUnitStartUtc"] == "2030-03-29T23:00:00Z"
            return ok(
                TimeUnitStartsUtc=["2030-03-29T23:00:00Z", "2030-03-30T23:00:00Z"],
                ResourceCategoryAvailabilities=[
                    dict(
                        ResourceCategoryId=room,
                        Metrics=dict(
                            UsableResources=[3, 2],
                            Occupied=[2, 1],
                            PublicAvailabilityAdjustment=[0, 0],
                        ),
                    )
                ],
            )
        if op == "reservations/price":
            return ok(
                ReservationPrices=[
                    dict(
                        Identifier="0",
                        TotalAmount=dict(Currency="GBP", GrossValue=220),
                        AdditionalExpenses=[
                            dict(Type="CityTax", Amount=dict(Currency="GBP", GrossValue=3.6))
                        ],
                    )
                ]
            )
        if op == "reservations/add":
            assert body["SendConfirmationEmail"] is False
            assert body["CheckOverbooking"] is body["CheckRateApplicability"] is True
            (new,) = body["Reservations"]
            assert new["CustomerId"] == profile["guest"] and "CreditCardId" not in new
            assert new["ChannelNumber"] == "a" * 32
            assert (
                new["StartUtc"] == "2030-03-30T14:00:00Z"
                and new["EndUtc"] == "2030-04-01T08:00:00Z"
            )
            return ok(Reservations=[])
        if op == "reservations/getAll/2023-06-06":
            assert body["ChannelNumbers"] == ["a" * 32] and body["AccountIds"] == [profile["guest"]]
            return ok(Reservations=[proof], Cursor="opaque")
        if op == "orderItems/getAll":
            assert body["ServiceOrderIds"] == [proof["Id"]]
            return ok(OrderItems=bill, Cursor="opaque")
        raise AssertionError(op)

    adapter.transport = httpx.MockTransport(handle)
    binding = adapter.binding()
    (selected,) = adapter.offers(query, binding)
    row = dict(
        reference="a" * 32,
        query=query.model_dump(mode="json"),
        selected=selected,
        binding=binding,
        approved=22360,
    )
    return adapter, query, row, proof, bill, calls


def test_demo_hotel_reads_both_booking_and_open_bill_across_dst(sample):
    adapter, q, row, proof, bill, calls = sample
    assert row["selected"]["total_minor"] == 22360
    assert adapter.recheck(q, row["selected"], row["binding"]) == row["selected"]
    adapter.submit(row, lambda: None)
    assert adapter.receipt(row) == {"number": "2341", "paid": False}
    assert calls[-3:] == ["reservations/add", "reservations/getAll/2023-06-06", "orderItems/getAll"]


def test_busy_demo_recovers_on_the_original_card_without_another_model_turn(
    tmp_path, sample, monkeypatch
):
    from desk.app import create_app
    from desk.merchant_sites import mews_demo
    from session_protocol_fixture import install_session_protocol
    from test_market_flight_conversation import send
    from test_merchant_checkout import login, PATH

    adapter, query, row, _, _, calls = sample
    app = create_app(
        tmp_path / "tenant",
        password="fixture",
        scheduler=False,
        connector_configs=(),
        clock=lambda: datetime(2030, 3, 1, tzinfo=UTC),
    )
    rt = app.state.runtime
    rt.site_offers.providers["mews"] = adapter
    model = install_session_protocol(rt)
    model.next_calls = [("merchant_search", query.model_dump(mode="json"))]
    owner = login(app)
    original = adapter.transport
    hits = []

    def throttled(req):
        hits.append(req.url.path)
        return httpx.Response(
            429,
            headers={
                "Date": "Mon, 02 Mar 2026 00:01:01 GMT",
                "Retry-After": "Mon, 02 Mar 2026 00:01:07 GMT",
            },
        )

    adapter.transport = httpx.MockTransport(throttled)
    now = 4
    monkeypatch.setattr(mews_demo, "monotonic", lambda: now)
    reply = send(owner, "用 Mews 演示酒店试订一间房，两名成人，3 月 30 日住到 4 月 1 日", "room")
    card = reply["site_review"]
    assert card["issue"] == "busy" and not card["offers"] and card["retry_seconds"] >= 6
    url = PATH + card["id"]
    req = dict(conversation_id=reply["conversation_id"], version=card["version"], action="refresh")
    assert login(app).post(url, json=req).status_code == 404
    again = owner.post(url, json=req).raise_for_status().json()
    assert len(hits) == 1 and again["issue"] == "busy" and again["query"] == card["query"]
    adapter.transport = original
    now += 8
    fixed = owner.post(url, json=req | {"version": again["version"]}).raise_for_status().json()
    assert not fixed.get("issue") and fixed["offers"] == [row["selected"]]
    assert fixed["query"] == card["query"] and len(model.creations) == 1
    assert owner.post(url, json=req | {"version": fixed["version"]}).status_code == 409
    assert "reservations/add" not in calls


def test_short_wait_retries_only_a_read_never_reservations_add(sample, monkeypatch):
    from desk.merchant_sites import mews_demo

    adapter, _, row, *_ = sample
    clock = [3]
    attempts = []

    def busy(req):
        attempts.append(req.url.path)
        return httpx.Response(429, headers={"Retry-After": "1"})

    adapter.transport = httpx.MockTransport(busy)
    monkeypatch.setattr(mews_demo, "monotonic", lambda: clock[0])
    monkeypatch.setattr(mews_demo, "sleep", lambda delay: clock.__setitem__(0, clock[0] + delay))
    with pytest.raises(DomainError, match="SITE_BUSY"):
        adapter.submit(row, lambda: None)
    assert len(attempts) == 1 and attempts[0].endswith("/reservations/add")
    clock[0] += 3
    with pytest.raises(DomainError, match="SITE_BUSY"):
        adapter.receipt(row)
    assert len(attempts) == 3 and attempts[1] == attempts[2] and "getAll" in attempts[1]


@pytest.mark.parametrize(
    "change",
    [
        {"State": "Optional"},
        {"ChannelNumber": "other"},
        {"AccountId": "different guest"},
        {"CancelledUtc": "2030-01-01T00:00:00Z"},
        {"RateId": "other"},
        {"ScheduledEndUtc": "2030-04-02T08:00:00Z"},
        {"PersonCounts": []},
    ],
)
def test_wrong_hotel_record_stops_before_billing(sample, change):
    adapter, q, row, proof, bill, calls = sample
    proof.update(change)
    with pytest.raises(DomainError):
        adapter.receipt(row)
    assert "orderItems/getAll" not in calls


def test_moved_tax_duplicate_or_missing_billing_item_never_verifies(sample):
    adapter, q, row, proof, bill, calls = sample
    changed = deepcopy(bill)
    changed[1]["Amount"]["GrossValue"] += 1
    changed[2]["Amount"]["GrossValue"] -= 1
    for invalid in (changed, bill + [bill[0]], bill[:-1], []):
        bill[:] = invalid
        with pytest.raises(DomainError):
            adapter.receipt(row)
