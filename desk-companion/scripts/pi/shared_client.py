#!/usr/bin/env python3
"""Opt a Pi kiosk into one trusted Alice service, without storing a password."""

import argparse
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import tempfile
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, HTTPRedirectHandler, ProxyHandler, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def canonical_origin(value):
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    port = parsed.port
    normalized = "https://" + host + (f":{port}" if port and port != 443 else "")
    if (
        value != normalized
        or not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host)
        or ".." in host
        or host in {"127.0.0.1", "localhost"}
        or host.endswith(".localhost")
    ):
        raise ValueError("Use the exact Alice HTTPS service address without a path or login.")
    return value


def verify(value):
    origin = canonical_origin(value)
    opener = build_opener(
        ProxyHandler({}), NoRedirect(), HTTPSHandler(context=ssl.create_default_context())
    )
    with opener.open(origin + "/api/session-mode", timeout=12) as response:
        if response.status != 200 or response.headers.get_content_type() != "application/json":
            raise ValueError("Alice service unavailable")
        mode = json.loads(response.read(4097))
    if (
        mode.get("shared_service") is not True
        or mode.get("automatic_owner") is not False
        or mode.get("signed_in") is not False
        or mode.get("local_preview") is not False
    ):
        raise ValueError("Expected a private Alice service requiring sign-in")
    return origin


def read(address):
    st = address.lstat()
    if (
        address.is_symlink()
        or not address.is_file()
        or st.st_size > 512
        or st.st_mode & 0o077
        or st.st_uid != os.getuid()
    ):
        raise ValueError("Expected an owner-only address file")
    return canonical_origin(address.read_text(encoding="ascii").rstrip("\n"))


def set_origin(address, value):
    origin = verify(value)
    if address.exists() or address.is_symlink():
        read(address)
    address.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if address.parent.is_symlink() or address.parent.stat().st_uid != os.getuid():
        raise ValueError("Expected the device owner's configuration directory")
    with tempfile.NamedTemporaryFile(dir=address.parent, mode="w", delete=False) as tmp:
        tmp.write(origin + "\n")
        tmp.flush()
        os.fsync(tmp.fileno())
    Path(tmp.name).replace(address)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", metavar="HTTPS_ORIGIN")
    mode.add_argument("--connect", metavar="HTTPS_ORIGIN")
    mode.add_argument("--local", action="store_true")
    mode.add_argument("--launch", action="store_true")
    args = parser.parse_args()
    address = Path.home() / ".config" / "desk-companion" / "shared-origin"
    if args.check:
        verify(args.check)
        print("Alice HTTPS endpoint verified. No local change.")
    elif args.connect:
        set_origin(address, args.connect)
        print("Connected. Start the Alice screen and sign in. No password was saved.")
    elif args.local:
        if address.exists():
            read(address)
            address.unlink()
        print("Local kiosk selected. Existing local data is unchanged.")
    else:
        origin = read(address)
        root = Path(__file__).resolve().parents[1]
        state = Path.home() / ".local" / "state" / "alice-shared"
        env = {
            **os.environ,
            "DESK_KIOSK_URL": origin + "/?surface=device&lang=zh",
            "XDG_STATE_HOME": str(state),
        }
        # Keep the local browser and the connected browser in different profiles.
        # Let the app report an outage. Never switch accounts on network failure.
        subprocess.run([str(root / "kiosk.sh")], env=env, check=True)


if __name__ == "__main__":
    main()
