"""Enroll a Nuitée sandbox or production profile on an owner-operated desk."""

import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import tempfile

from desk.flight_booking.nuitee_sandbox import credentials, valid_keys
from desk.vault import Vault


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--production", action="store_true", help="enroll a production API key")
    parser.add_argument(
        "--replace", action="store_true", help="rotate the keys in an existing profile of the same environment"
    )
    args = parser.parse_args()
    os.umask(0o077)
    directory = args.directory.expanduser().absolute()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (
        directory.resolve() != directory
        or directory.stat().st_mode & 0o077
        or directory.stat().st_uid != os.getuid()
    ):
        raise SystemExit("Choose an owner-only directory (0700) outside the repository.")
    target = directory / "account.sealed"
    for path in (target, directory / "vault.key"):
        if path.is_symlink() or (
            path.exists()
            and (
                not path.is_file()
                or path.stat().st_uid != os.getuid()
                or path.stat().st_mode & 0o077
            )
        ):
            raise SystemExit("Existing credential files must be owner-only regular files.")
    if target.exists() and not args.replace:
        raise SystemExit("A profile already exists. Use --replace only when rotating its keys.")
    if target.exists() and credentials(directory, production=args.production) is None:
        raise SystemExit("Choose a separate directory for this environment.")
    environment = "Production" if args.production else "Sandbox"
    bundle = {"private": getpass(f"{environment} API key: ").strip()}
    if not args.production:
        bundle["public"] = getpass("Sandbox Stripe publishable key: ").strip()
    if not valid_keys(bundle, production=args.production):
        raise SystemExit(
            "Expected a prod_ API key." if args.production else "Expected a sand_ API key and a pk_test_ payment key."
        )
    vault = Vault(directory)
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as temp:
        temp.write(vault.encrypt(json.dumps(bundle)).encode())
    staged = Path(temp.name)
    try:
        if args.replace:
            os.replace(staged, target)
        else:
            os.link(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    variable = "DESK_NUITEE_PRODUCTION_PROFILE" if args.production else "DESK_NUITEE_SANDBOX_PROFILE"
    print(f"{environment} profile saved. Set {variable} to its directory.")


if __name__ == "__main__":
    main()
