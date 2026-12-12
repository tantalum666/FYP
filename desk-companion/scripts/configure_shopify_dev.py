"""Enroll one owned Shopify dev store for unpaid drafts and test receipt readback."""

import argparse
from getpass import getpass
import json
import os
from pathlib import Path
import tempfile

from desk.private_file import write_private
from desk.shopify_development import DevStore, DOMAIN, profile
from desk.store import DomainError
from desk.vault import Vault


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--domain", required=True, help="The exact development store myshopify.com domain")
    parser.add_argument("--test-gateway", action="store_true", required=True,
                        help="The Test payment gateway (Bogus) has been activated in this development store")
    parser.add_argument("--rotate", action="store_true", help="Replace credentials for the same store only")
    args = parser.parse_args()
    os.umask(0o077)
    directory = args.directory.expanduser().absolute()
    domain = args.domain.strip().lower()
    if not DOMAIN.fullmatch(domain) or directory.is_relative_to(Path(__file__).resolve().parents[2]):
        parser.error("Use a myshopify.com hostname and a private profile outside the repository.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (directory != directory.resolve() or directory.stat().st_mode & 0o077
            or directory.stat().st_uid != os.getuid()):
        parser.error("Use an owner-only directory (0700).")
    target = directory / "shopify-dev.sealed"
    for path in (directory / "vault.key", target):
        if path.is_symlink() or path.exists() and (
            not path.is_file() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077
        ):
            parser.error("Use owner-only credential files.")
    previous = profile(directory)
    if target.exists() and (not args.rotate or not previous or previous["domain"] != domain):
        parser.error("Use --rotate only for this store, or a fresh dedicated directory.")
    account = dict(domain=domain, gateway="bogus",
                   client_id=getpass("Client ID: ").strip(), client_secret=getpass("Client secret: ").strip())
    if not account["client_id"] or not account["client_secret"]:
        parser.error("Both Shopify application credentials are required.")
    try:
        account["shop_id"] = DevStore(account).check()
    except DomainError:
        parser.error("Could not verify a development store and the exact draft and order permissions.")
    if previous and previous["shop_id"] != account["shop_id"]:
        parser.error("The development store identity changed.")
    blob = Vault(directory).encrypt(json.dumps(account))
    if args.rotate:
        with tempfile.TemporaryDirectory(dir=directory) as stage:
            temp = Path(stage) / "profile"
            write_private(temp, blob)
            os.replace(temp, target)
    else:
        write_private(target, blob)
    if profile(directory) != account:
        parser.error("Profile could not be read back.")
    print("Shopify dev store verified. Set DESK_SHOPIFY_DEV_PROFILE to", directory)
    print("A test payment is verified only after the hosted checkout returns a matching test transaction.")


if __name__ == "__main__":
    main()
