"""Scheduled copies of the local SQLite file. Credentials files are not copied."""

import fcntl
import os
import re
import sqlite3
import stat
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import mkstemp

from .calendar import iso
from .log import log_event

# Newest files kept. Older names that match the backup pattern are removed.
RETENTION = 7
# The scheduler may call tick more often; a new file is written only after this age.
MIN_AGE = timedelta(hours=24)
CHECK_INTERVAL_SECONDS = 3600
_NAME = re.compile(r"^desk-\d{8}T\d{6}Z\.sqlite3$")


def _stamp(name: str) -> datetime:
    return datetime.strptime(name[5:20], "%Y%m%dT%H%M%S").replace(tzinfo=UTC)


def check_snapshot(db, *, legacy=False):
    if not db.execute("SELECT revision FROM state WHERE id=1").fetchone():
        raise OSError("Incomplete desk backup")
    if [row[0] for row in db.execute("PRAGMA quick_check")] != ["ok"]:
        raise OSError("Invalid desk backup")
    if not legacy and not db.execute("SELECT created_at FROM desk_backup_manifest").fetchone():
        raise OSError("Unmarked desk backup")


def _check_copy(path):
    # Check the file by itself. Neither a sidecar WAL nor an empty SQLite
    # database may turn a failed copy into a successful backup.
    try:
        with closing(sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            check_snapshot(db)
    except sqlite3.Error as error:
        raise OSError("Unreadable desk backup") from error


class LocalBackups:
    def __init__(self, runtime):
        self.store = runtime.store
        self.directory = self.store.directory / "backups"
        self.health = "idle"

    def tick(self):
        try:
            result = self._tick()
        except Exception as error:
            self.health = "retrying_after_error"
            log_event("backup", outcome="retrying_after_error", error_type=type(error).__name__)
            raise
        self.health = "ready"
        return result

    def describe(self):
        files = self._files(self.store.clock())
        if not files or _stamp(files[-1].name) > self.store.clock():
            return {"last_at": None, "file_name": None, "bytes": None, "retained": 0}
        newest = files[-1]
        return {
            "last_at": iso(_stamp(newest.name)),
            "file_name": newest.name,
            "bytes": newest.stat().st_size,
            "retained": len(files),
        }

    def _tick(self):
        self.directory.mkdir(mode=0o700, exist_ok=True)
        # The service and a foreground check can overlap. Never operate on
        # a linked directory or change permissions on its destination.
        directory = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            fcntl.flock(directory, fcntl.LOCK_EX)
            os.fchmod(directory, 0o700)
            return self._copy_if_due(directory)
        finally:
            os.close(directory)

    def _copy_if_due(self, directory):
        now = self.store.clock().astimezone(UTC)
        files = self._files(now)
        if files and timedelta() <= now - _stamp(files[-1].name) < MIN_AGE:
            retained = self._prune(files)
            return {"written": False, "retained": retained}
        name = "desk-" + now.strftime("%Y%m%dT%H%M%SZ") + ".sqlite3"
        descriptor, temporary = mkstemp(dir=self.directory, prefix=name + ".", suffix=".partial")
        partial = Path(temporary)
        try:
            self.store.backup(partial)
            _check_copy(partial)
            os.fsync(descriptor)
            os.replace(partial.name, name, src_dir_fd=directory, dst_dir_fd=directory)
        finally:
            os.close(descriptor)
            partial.unlink(missing_ok=True)
        log_event("backup", outcome="written", file_name=name)
        retained = self._prune(self._files(now))
        return {"written": True, "file_name": name, "retained": retained}

    def _files(self, now):
        if self.directory.is_symlink() or not self.directory.is_dir():
            return []
        found = []
        for path in self.directory.iterdir():
            if not _NAME.fullmatch(path.name):
                continue
            try:
                stamp = _stamp(path.name)
                info = path.lstat()
            except (ValueError, FileNotFoundError):
                continue
            if stat.S_ISREG(info.st_mode):
                found.append((stamp <= now, path))
        # Keep a current recovery point even after correcting a fast RTC.
        return [path for _, path in sorted(found)]

    def _prune(self, files):
        extra = files[:-RETENTION] if len(files) > RETENTION else []
        for old in extra:
            old.unlink()
        return len(files) - len(extra)
