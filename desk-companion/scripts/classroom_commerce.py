"""Find everyday Alice, check its test merchants, or run an isolated developer fixture."""

import argparse
import json
import os
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory

SHARED_SETTINGS = {
    "DESK_OPENAI_CREDENTIAL_FILE",
    "DESK_TEXT_PROVIDER",
    "DESK_TEXT_MODEL",
    "DESK_TEXT_ENDPOINT",
    "DESK_TEXT_API_KEY",
    "DESK_OPENAI_PROXY_URL",
    "DESK_OPENAI_DAILY_LEDGER",
    "DESK_NUITEE_SANDBOX_PROFILE",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-env", type=Path, help="Existing Alice service environment"
    )
    parser.add_argument(
        "--merchant-config",
        type=Path,
        help="Classroom-only Woo and Stripe test enrolment",
    )
    parser.add_argument(
        "--state", type=Path, help="Data directory for an isolated test fixture"
    )
    parser.add_argument("--port", type=int, help="Explicit loopback port for an isolated developer fixture")
    parser.add_argument(
        "--voice",
        action="store_true",
        help="Enable the enrolled OpenAI Live voice when the microphone is used",
    )
    parser.add_argument(
        "--check", action="store_true", help="Read and verify the enrolled test merchants"
    )
    parser.add_argument(
        "--check-demo",
        action="store_true",
        help="Get a current delivered notebook quote and a repriced return fare. Creates no order.",
    )
    args = parser.parse_args()
    if args.port is None and not (args.check or args.check_demo):
        print("http://127.0.0.1:8831/?page=assistant&conversation=open")
        return
    if not args.source_env or not args.merchant_config:
        parser.error("Provide the enrolled test merchant and the source environment for this check or fixture.")
    if args.port is not None and not args.state:
        parser.error("An isolated fixture requires its own --state directory.")
    os.umask(0o077)
    for key in list(os.environ):
        if key.startswith("DESK_"):
            os.environ.pop(key)
    allowed = set(SHARED_SETTINGS)
    if args.voice:
        allowed.update(
            {
                "DESK_VOICE_PROVIDER",
                "DESK_VOICE_MODEL",
                "DESK_VOICE_ENDPOINT",
                "DESK_VOICE_API_KEY",
                "DESK_VOICE_VOICE",
                "DESK_LIVE_BACKEND_MODEL",
            }
        )
    for line in args.source_env.read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator and key in allowed:
            os.environ[key] = " ".join(shlex.split(value))
    if not os.getenv("DESK_OPENAI_DAILY_LEDGER"):
        parser.error("The shared daily and monthly API budget ledger is required.")
    if (args.state and args.state.resolve() == args.source_env.resolve().parent) or args.port == 8831:
        parser.error("Choose the classroom directory and port, separate from the everyday desk.")
    os.environ.update(
        DESK_CLASSROOM_COMMERCE="0" if args.check or args.check_demo else "1",
        DESK_CLASSROOM_MERCHANT_CONFIG=str(args.merchant_config.resolve()),
        DESK_WOO_SANDBOX_CONFIG=str(args.merchant_config.resolve()),
        DESK_AUTO_OWNER="1",
        DESK_TEXT_BACKGROUND="0",
        DESK_VOICE_PROVIDER=os.getenv("DESK_VOICE_PROVIDER", "none") if args.voice else "none",
        DESK_LETSFG_SANDBOX_ENABLED="1",
    )
    if args.check or args.check_demo:
        from desk.flight_booking.agency_card import AgencyTestCard
        from desk.flight_booking.nuitee_sandbox import credentials
        from desk.shop_checkout.provider import WooSandbox

        provider = WooSandbox(str(args.merchant_config.resolve()), classroom=True)
        with provider.shop(), provider.stripe() as (stripe, _):
            method = stripe.get("payment_methods/pm_card_visa")
            method.raise_for_status()
            if not (
                method.json().get("livemode") is False
                and (method.json().get("card") or {}).get("last4") == "4242"
            ):
                parser.error("The classroom test Visa could not be verified.")
        AgencyTestCard(provider).account()
        if not credentials(os.getenv("DESK_NUITEE_SANDBOX_PROFILE")):
            parser.error("Enrol the Nuitée sandbox before starting a classroom flight.")
        if args.check_demo:
            from desk.app import create_app
            from desk.classroom_readiness import quote_demo
            from desk.store import DomainError

            with TemporaryDirectory(prefix="alice-practice-check-") as scratch:
                runtime = create_app(
                    Path(scratch), scheduler=False, connector_configs=()
                ).state.runtime
                try:
                    print(json.dumps(quote_demo(runtime), ensure_ascii=False))
                except DomainError as error:
                    parser.error(
                        "The classroom merchant did not return a current demo quote ("
                        + error.code
                        + ")."
                    )
            return
        print(
            "WooCommerce test gateway and Stripe test Visa verified. Nuitée sandbox profile enrolled."
        )
        return

    from desk.app import create_app
    import uvicorn

    app = create_app(
        args.state,
        scheduler=False,
        commerce_worker=True,
        connector_configs=(),
        development_origin=f"http://127.0.0.1:{args.port}",
    )
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning", access_log=False)


if __name__ == "__main__":
    main()
