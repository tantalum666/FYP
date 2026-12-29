"""A notification write and its matching transition cannot be torn apart."""

from datetime import timedelta

import pytest

from desk.app import create_app
from test_personal_plans import track, w  # noqa: F401


def notices(rt):
    with rt.store.connection() as db:
        return db.execute("SELECT id FROM notice_inbox WHERE id LIKE 'trip-%'").fetchall()


@pytest.mark.parametrize("revoke", [False, True])
def test_inbox_failure_then_restart(w, monkeypatch, revoke):  # noqa: F811
    saved = track(w)
    w.now += timedelta(minutes=32)
    w.room_amount -= 100

    def disk_failure(*args):
        raise OSError("interrupted inbox write")

    with monkeypatch.context() as patch:
        patch.setattr(w.rt.notify.channels[0], "accept", disk_failure)
        with pytest.raises(OSError):
            w.rt.personal_plans.tick()
    assert not notices(w.rt)
    # Restart on the same durable data. Keep supplier HTTP mocked, including
    # Google free/busy. Wait out the original in-progress lease, not the watch.
    if revoke:
        w.rt.store.logout(w.owner["session"])
    w.now += timedelta(minutes=3)
    rt = create_app(
        w.rt.store.directory, password="fixture", scheduler=False, clock=lambda: w.now
    ).state.runtime
    rt.hotel_rates.transport = w.rt.hotel_rates.transport
    rt.live_flight_checkouts.nuitee.transport = w.rt.live_flight_checkouts.nuitee.transport
    rt.google.transport = w.rt.google.transport
    calls = len(w.legs)
    rt.personal_plans.tick()
    rt.personal_plans.tick()
    if revoke:
        assert not notices(rt) and len(w.legs) == calls
    else:
        assert len(notices(rt)) == 1
        assert len(w.legs) == calls + 1
        assert rt.personal_plans.read(w.owner, None, saved["id"])["observation"]["state"] == "lower"
        with rt.store.connection() as db:
            assert (
                db.execute(
                    "SELECT COUNT(*) FROM notice_deliveries WHERE channel='in_app' AND notice_id LIKE 'trip-%'"
                ).fetchone()[0]
                == 1
            )
