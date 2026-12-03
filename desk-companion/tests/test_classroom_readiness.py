"""The teaching-day probe verifies current prices without opening a money operation."""

from datetime import UTC, datetime
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from desk import classroom_readiness
from desk.store import DomainError


def test_default_launcher_points_at_the_existing_daily_desk(tmp_path):
    script = Path(__file__).resolve().parents[1] / "scripts" / "classroom_commerce.py"
    result = subprocess.run([sys.executable, str(script)], cwd=tmp_path, capture_output=True,
                            text=True, timeout=5, check=True)
    assert result.stdout.strip() == "http://127.0.0.1:8831/?page=assistant&conversation=open"
    assert not any(tmp_path.iterdir())


def seller(sku="FYP-CLASS-A5-DOT"):
    def quote(request):
        (item,) = request.requested_items()
        assert item.product == "FYP-CLASS-A5-DOT" and item.quantity == 1
        return {
            "terms": {
                "items": [{"sku": sku, "quantity": 1}],
                "subtotal_minor": 2400,
                "shipping_minor": 800,
                "total_minor": 3200,
                "currency": "HKD",
            }
        }

    return SimpleNamespace(quote=quote)


def test_probe_reprices_real_route_spec_and_requires_its_actual_basket(monkeypatch):
    rt = SimpleNamespace(
        store=SimpleNamespace(clock=lambda: datetime(2026, 12, 3, tzinfo=UTC)),
        shop_orders=SimpleNamespace(classroom_provider=seller()),
        live_flight_checkouts=SimpleNamespace(
            classroom=True,
            agency_card=object(),
            nuitee=SimpleNamespace(require_account=lambda: "test-account"),
        ),
    )
    checked = []

    def read(runtime, row, guard, ceiling):
        trip = row["market"]
        assert trip["origin"] == ["HKG"] and trip["destination"] == ["NRT"]
        assert (trip["departure"], trip["return_date"], trip["adults"], trip["checked_bag_kg"]) == (
            "2026-12-17",
            "2026-12-22",
            1,
            20,
        )
        assert row["provider"] == "nuitee_sandbox" and row["settlement"] == "agency_sandbox"
        checked.append(True)
        return 530635, None

    monkeypatch.setattr(classroom_readiness, "flight_amount", read)
    answer = classroom_readiness.quote_demo(rt)
    assert checked == [True] and answer["flight"]["repriced_party_total_minor"] == 530635
    assert answer["shopping"]["total_minor"] == 3200 and answer["shopping"]["shipping_minor"] == 800
    rt.shop_orders.classroom_provider = seller("different-product")
    with pytest.raises(DomainError, match="CLASSROOM_BASKET_UNVERIFIED"):
        classroom_readiness.quote_demo(rt)
    assert checked == [True]
    rt.live_flight_checkouts.classroom = False
    rt.shop_orders.classroom_provider = seller()
    assert classroom_readiness.quote_demo(rt)["shopping"]["total_minor"] == 3200
    rt.live_flight_checkouts.agency_card = None
    with pytest.raises(DomainError, match="CLASSROOM_COMMERCE_DISABLED"):
        classroom_readiness.quote_demo(rt)
