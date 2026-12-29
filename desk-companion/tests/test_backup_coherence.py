"""One user action must be either wholly absent or wholly present in a portable backup."""

from datetime import UTC, datetime

from desk.runtime import Runtime
from desk.schemas import CreateEvents, EventInput
from desk.store import Store
from desk.tasks import TaskInput


def test_new_plan_committed_during_export_does_not_leave_a_task_without_its_slot(tmp_path, monkeypatch):
    store = Store(tmp_path, password="fixture-only", clock=lambda: datetime(2026, 10, 2, tzinfo=UTC))
    runtime = Runtime(store)
    read = store.data

    def concurrent_plan(reader):
        captured = read(reader)
        with store.connection(write=True) as other:
            store.insert_events(other, CreateEvents(event=EventInput(
                title="Rehearsal", start_local="2026-10-04T10:00", end_local="2026-10-04T11:00",
            )), "manual")
            runtime.tasks.insert_task(other, TaskInput(title="Pack for rehearsal"))
            store.bump(other)
        return captured

    with monkeypatch.context() as patch:
        patch.setattr(store, "data", concurrent_plan)
        before = runtime.exchange.backup()["payload"]
    after = runtime.exchange.backup()["payload"]
    assert not before["events"]
    assert not before["task_bundle"]["tasks"]
    assert [e["title"] for e in after["events"]] == ["Rehearsal"]
    assert [t["title"] for t in after["task_bundle"]["tasks"]] == ["Pack for rehearsal"]


def test_old_snapshot_cannot_reactivate_logged_out_owner_or_pending_orders(tmp_path):
    import shutil
    import pytest
    from desk.store import DomainError

    store = Store(tmp_path / "source", password="fixture-only")
    runtime = Runtime(store)
    session = store.create_owner_session()
    snapshot = runtime.backups.directory / runtime.backups.tick()["file_name"]
    store.logout(session)
    assert not store.session_valid(session)
    restored = tmp_path / "detached"
    restored.mkdir(mode=0o700)
    shutil.copyfile(snapshot, restored / "desk.sqlite3")
    with pytest.raises(DomainError, match="BACKUP_REVIEW_REQUIRED"):
        Store(restored, password="fixture-only")


def test_detached_snapshot_exports_only_business_data_for_review(tmp_path):
    import json
    from pathlib import Path
    import subprocess
    import sys
    from desk.exchange import BackupInput, ImportApply

    source = Store(tmp_path / "source", password="fixture-only")
    runtime = Runtime(source)
    runtime.tasks.create(TaskInput(title="Pack for rehearsal"), "source-task")
    source.create_owner_session()
    with source.connection(write=True) as db:
        db.execute("INSERT INTO sandbox_hotel_checkouts(id,owner,chat,data) VALUES(?,?,?,?)",
                   ("sample-order", "prior-owner", "prior-chat", '{"state":"submitting"}'))
    snapshot = runtime.backups.directory / runtime.backups.tick()["file_name"]
    before = snapshot.read_bytes()
    output = tmp_path / "recover.json"
    script = Path(__file__).resolve().parents[1] / "scripts/recover_business_backup.py"

    def extract(file=snapshot):
        return subprocess.run(
            [sys.executable, str(script), "--snapshot", str(file), "--output", str(output)],
            cwd=tmp_path, capture_output=True, text=True, timeout=30,
        )

    run = extract()
    assert run.returncode == 0, run.stdout + run.stderr
    assert not (output.stat().st_mode & 0o077)
    data = output.read_text()
    assert json.loads(data)["payload"] == runtime.exchange.backup()["payload"]
    assert "sample-order" not in data and "prior-owner" not in data
    assert extract().returncode != 0 and output.read_text() == data
    assert snapshot.read_bytes() == before
    target = Runtime(Store(tmp_path / "target", password="different-owner"))
    preview = target.exchange.preview_backup(BackupInput(content=data), "review")
    assert not target.tasks.export()["tasks"]
    applied = target.exchange.apply(preview["preview_id"], ImportApply(), "recover")
    assert applied["tasks_created"] == 1 and target.tasks.export()["tasks"][0]["paused"]
    with target.store.connection() as db:
        for table in ("sessions", "sandbox_hotel_checkouts", "personal_trip_grants"):
            assert not db.execute(f"SELECT 1 FROM {table}").fetchone()
    output.unlink()
    wrong = tmp_path / "incomplete.sqlite3"
    wrong.write_bytes(before[:2048])
    wrong.chmod(0o600)
    assert extract(wrong).returncode != 0 and not output.exists()
    link = tmp_path / "linked.sqlite3"
    link.symlink_to(snapshot)
    assert extract(link).returncode != 0 and not output.exists()
