import subprocess
from pathlib import Path
import os

import pytest

from scripts.pi import shared_client


@pytest.mark.parametrize(
    "origin",
    [
        "file:///etc/hosts",
        "http://desk.example.org",
        "https://user@desk.example.org",
        "https://desk.example.org/a",
        "https://invalid/;echo",
        "https://127.0.0.1",
        "https://example.org?secret=1",
        "https://a.example\nX-Test:1",
    ],
)
def test_only_exact_tls_addresses_are_admitted(origin):
    with pytest.raises(ValueError):
        shared_client.canonical_origin(origin)


def test_kiosk_without_local_api_and_explicit_return(tmp_path, monkeypatch):
    address = tmp_path / ".config" / "desk-companion" / "shared-origin"
    origin = "https://desk.example.org:9443"
    monkeypatch.setattr(shared_client, "verify", shared_client.canonical_origin)
    shared_client.set_origin(address, origin)
    assert shared_client.read(address) == origin and address.stat().st_mode & 0o077 == 0
    root = tmp_path / "example release"
    scripts = root / "scripts"
    pi = scripts / "pi"
    pi.mkdir(parents=True)
    from shutil import copy2

    for name in ["session.sh", "shared_client.py"]:
        copy2(Path(shared_client.__file__).parent / name, pi / name)
    stub = scripts / "kiosk.sh"
    stub.write_text('#!/bin/sh\necho "$DESK_KIOSK_URL"\necho "$XDG_STATE_HOME"\n')
    stub.chmod(0o755)
    for command in ("systemctl", "dbus-update-activation-environment"):
        f = tmp_path / command
        f.write_text('#!/bin/sh\necho "$*"\n')
        f.chmod(0o755)

    def run():
        return subprocess.check_output(
            [str(pi / "session.sh")],
            env={
                **os.environ,
                "HOME": str(tmp_path),
                "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            },
            text=True,
        )

    result = run()
    assert "restart desk-companion" not in result
    assert origin + "/?surface=device&lang=zh" in result
    assert "/.local/state/alice-shared" in result
    address.chmod(0o644)
    with pytest.raises(ValueError):
        shared_client.read(address)
    address.chmod(0o600)
    address.unlink()
    assert "restart desk-companion.service" in run()
