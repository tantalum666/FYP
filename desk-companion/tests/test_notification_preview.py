from datetime import UTC, datetime
import json

import pytest

from desk.app import create_app
from desk.notification_preview import new_message, web_envelope
from desk.notify import Notice
from desk.store import DomainError
from desk.workspace_data import PreferencesUpdate, WorkspacePreferences
from test_global_weather import login


def test_preview_selects_current_authorized_finding_and_rechecks_on_delivery(tmp_path, monkeypatch):
    app = create_app(
        tmp_path,
        password="fixture",
        scheduler=False,
        clock=lambda: datetime(2026, 12, 2, 2, tzinfo=UTC),
    )
    rt = app.state.runtime
    c = login(app)
    ident = "private-marker-internal"
    rt.notify.publish(
        Notice(
            ident, "initiative", "Open Alice", "打开", "Private fallback", "错误原文", "why", "原因"
        ),
        quiet=False,
    )
    route = f"/api/notices/{ident}/preview"

    def read():
        return c.get(route).json()["preview"]

    assert read() == new_message(ident) and "private" not in json.dumps(read())
    original = rt.data.preferences()
    v = original.pop("version")
    old = dict(original)
    old.pop("notification_preview")

    def update(version, data, *, owner=True):
        return rt.data.update(
            PreferencesUpdate(expected_version=version, preferences=WorkspacePreferences(**data)),
            f"preview-{version}-{owner}-{len(data)}",
            owner=owner,
        )

    with pytest.raises(DomainError) as denied:
        update(v, {**old, "notification_preview": "details"}, owner=False)
    assert denied.value.code == "OWNER_REQUIRED"
    saved = update(v, {**old, "notification_preview": "details"})
    current = {"notice_id": ident, "message_en": "A sample deadline", "message_zh": "示例截止日期"}
    monkeypatch.setattr(rt.initiative, "current", lambda **_: [current])
    assert read()["body_zh"] == "示例截止日期"
    wakeup = web_envelope(ident, read())
    assert wakeup["preview_id"] == ident and "deadline" not in json.dumps(wakeup)
    assert update(saved["version"], old)["notification_preview"] == "details"  # pre-upgrade client
    current["withdrawn"] = True
    assert read() is None
    del current["withdrawn"]
    with pytest.raises(DomainError):
        update(v, {**old, "notification_preview": "generic"})
    version = rt.data.preferences()["version"]
    update(version, {**old, "notification_preview": "generic"})
    assert read() == new_message(ident)
    assert "preview_id" not in web_envelope(ident, read())
    rt.notify.dismiss(ident, "dismiss-preview")
    assert read() is None


def test_os_never_receives_private_morning_facts_in_details_mode(tmp_path):
    app = create_app(
        tmp_path,
        password="fixture",
        scheduler=False,
        clock=lambda: datetime(2026, 12, 2, 2, tzinfo=UTC),
    )
    rt = app.state.runtime
    rt.data.update(
        PreferencesUpdate(
            expected_version=1, preferences=WorkspacePreferences(notification_preview="details")
        ),
        "mode",
    )
    rt.notify.publish(
        Notice(
            "morning",
            "memory_morning",
            "private",
            "私人",
            "Private dentist marker",
            "私人记忆",
            "why",
            "原因",
        ),
        quiet=False,
    )
    assert rt.notify.preview("morning") == new_message("morning")
