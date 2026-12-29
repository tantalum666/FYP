"""Extract an Alice business export from a private, finished SQLite snapshot.

This command never starts Alice on the snapshot, resumes jobs, restores login
authority or overwrites a destination. Review the output in Import & share.
Only use a trusted snapshot from your own desk. Retain the original for reconciliation.
"""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import sys
import tempfile


def extract(source: Path, target: Path):
    from desk.backups import check_snapshot
    from desk.exchange import BackupInput
    from desk.private_file import write_private
    from desk.public_capture_schema import SCHEMA_VERSION
    from desk.runtime import Runtime
    from desk.store import Store

    info = source.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
        or info.st_nlink != 1
        or source.name == "desk.sqlite3"
        or any(os.path.lexists(str(source) + suffix) for suffix in ("-wal", "-journal", "-shm"))
        or target.suffix.lower() != ".json"
    ):
        raise ValueError("Expected a detached private snapshot and a new JSON file")

    # Reuse the ordinary export allowlist and import validation on a clean,
    # temporary desk. The only connection to the input is read-only.
    with tempfile.TemporaryDirectory() as scratch:
        runtime = Runtime(Store(Path(scratch), password=secrets.token_urlsafe(32)))
        uri = source.absolute().as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA_VERSION:
                raise ValueError("Unsupported snapshot version")
            check_snapshot(db, legacy=True)
            doc = runtime.exchange.backup(source=db)
        payload = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
        runtime.exchange.preview_backup(BackupInput(content=payload), "validate-extraction")
        if len(payload.encode()) > 100_000_000:
            raise ValueError("Too large to import")
        write_private(target, payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    # Do not inherit provider accounts or operator runtime locations.
    for key in tuple(os.environ):
        if key.startswith(("DESK_", "OPENAI_", "STRIPE_", "SHOPIFY_", "NUITEE_")):
            del os.environ[key]
    try:
        extract(args.snapshot, args.output)
    except Exception:
        print("No recovery verified. Check snapshot integrity, permissions, version and output path.")
        return 1
    print("Business export ready for review. No order, grant or sign-in was resumed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
