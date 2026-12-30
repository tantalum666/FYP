"""Optional booking against a single configured Mews development property.

Only dates, occupancy, operator-selected demo IDs and a generated reference leave
the desk. There is no live URL, guest form, charge or messaging operation.
"""

from datetime import UTC, datetime, time, timedelta
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
from pathlib import Path
import re
from time import monotonic, sleep
from threading import Lock
from zoneinfo import ZoneInfo

import httpx

from ..bounded_json import bounded_json_request
from ..store import DomainError
from .public import clean_text, minor
from .request import SiteQuery

DEMO_URL = "https://api.mews-demo.com/api/connector/v1/"
ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
READ = "reservations/getAll/2023-06-06"


def cooldown(headers):
    """The shared demo returns both absolute HTTP dates and delta-seconds."""
    wait = headers.get("retry-after", "")
    try:
        if wait.isdecimal():
            return max(1, int(wait)) if len(wait) <= 6 else 86400
        start = parsedate_to_datetime(headers["date"]) if headers.get("date") else datetime.now(UTC)
        return max(1, (parsedate_to_datetime(wait) - start).total_seconds() + 0.25)
    except (TypeError, ValueError, OverflowError):
        return 15


def verified(ok):
    if not ok:
        raise DomainError("SITE_UNVERIFIED", 502)


def utc(day, hour, zone):
    return (
        datetime.combine(day, time(hour), tzinfo=zone)
        .astimezone(UTC)
        .isoformat()
        .replace("+00:00", "Z")
    )


def instant(value):
    result = datetime.fromisoformat(value)
    verified(result.tzinfo is not None)
    return result.astimezone(UTC)


def price(result):
    total = result["TotalAmount"]
    verified(total["Currency"] == "GBP")
    base = minor(total["GrossValue"])
    verified(base)
    expenses = result["AdditionalExpenses"]
    verified(isinstance(expenses, list))
    extra = 0
    for line in expenses:
        value = line["Amount"]
        verified(value["Currency"] == "GBP" and line["Type"] == "CityTax")
        amount = minor(value["GrossValue"])
        verified(amount is not None)
        extra += amount
    return base, extra


class MewsDemo:
    def __init__(self):
        self.path = os.getenv("DESK_MEWS_DEMO_FILE")
        self.transport = None
        self._limit = Lock()
        self._not_before = 0

    def retry_in(self):
        with self._limit:
            return max(0.0, self._not_before - monotonic())

    def profile(self, binding=None):
        if not self.path:
            raise DomainError("SITE_DEMO_DISABLED", 409)
        p = Path(self.path)
        if (
            not p.is_absolute()
            or p.is_symlink()
            or not p.is_file()
            or p.stat().st_uid != os.getuid()
            or p.stat().st_mode & 0o077
        ):
            raise DomainError("SITE_DEMO_DISABLED", 409)
        raw = p.read_bytes()
        source = hashlib.sha256(DEMO_URL.encode() + raw).hexdigest()
        data = json.loads(raw)
        verified(binding is None or source == binding)
        verified(
            data["sandbox"] is True
            and data["timezone"] == "Europe/Budapest"
            and all(ID.fullmatch(data[k]) for k in ("service", "adult", "rate", "enterprise"))
            and isinstance(data["rooms"], dict)
            and 0 < len(data["rooms"]) <= 5
            and all(ID.fullmatch(k) and clean_text(v, 90) for k, v in data["rooms"].items())
            and ID.fullmatch(data["guest"])
            and all(
                isinstance(data[k], str) and 32 <= len(data[k]) <= 250
                for k in ("ClientToken", "AccessToken")
            )
        )
        return data, source

    def binding(self):
        return self.profile()[1]

    def call(self, cfg, operation, **body):
        if self.retry_in():
            raise DomainError("SITE_BUSY", 503)
        try:
            return self._request(cfg, operation, body)
        except DomainError as error:
            # Only a short, explicitly throttled read may be retried once.
            # Repricing on confirmation cannot cause an automatic resubmit.
            wait = self.retry_in()
            if error.code != "SITE_BUSY" or operation == "reservations/add" or not 0 < wait <= 2.5:
                raise
            sleep(wait)
            if self.retry_in():
                raise
            return self._request(cfg, operation, body)

    def _request(self, cfg, operation, body):
        verified(
            operation
            in {
                "services/getAvailability/2024-01-22",
                "reservations/price",
                "reservations/add",
                READ,
                "orderItems/getAll",
            }
        )
        data = {
            "Client": "Alice Journeys 1.0.0",
            "ClientToken": cfg["ClientToken"],
            "AccessToken": cfg["AccessToken"],
            **body,
        }
        try:
            with httpx.Client(
                transport=self.transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(12, connect=5),
            ) as c:
                result = bounded_json_request(
                    c,
                    "POST",
                    DEMO_URL + operation,
                    headers={"Content-Type": "application/json"},
                    json_body=data,
                    max_bytes=1_000_000,
                    clock=monotonic,
                    deadline=monotonic() + 16,
                )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                with self._limit:
                    self._not_before = max(
                        self._not_before, monotonic() + cooldown(exc.response.headers)
                    )
                raise DomainError("SITE_BUSY", 503) from None
            raise DomainError("SITE_UNVERIFIED", 502) from None
        verified(isinstance(result, dict))
        return result

    @staticmethod
    def params(cfg, q, room):
        zone = ZoneInfo(cfg["timezone"])
        return dict(
            StartUtc=utc(q.checkin, 15, zone),
            EndUtc=utc(q.checkout, 10, zone),
            RequestedCategoryId=room,
            RateId=cfg["rate"],
            PersonCounts=[{"AgeCategoryId": cfg["adult"], "Count": q.adults}],
        )

    def offers(self, query, binding):
        cfg, _ = self.profile(binding)
        zone = ZoneInfo(cfg["timezone"])
        units = (query.checkout - query.checkin).days
        verified(
            1 <= units <= 30 and query.rooms == 1 and 1 <= query.adults <= 2 and not query.children
        )
        days = [utc(query.checkin + timedelta(days=n), 0, zone) for n in range(units)]
        data = self.call(
            cfg,
            "services/getAvailability/2024-01-22",
            ServiceId=cfg["service"],
            FirstTimeUnitStartUtc=days[0],
            LastTimeUnitStartUtc=days[-1],
            Metrics=["Occupied", "UsableResources", "PublicAvailabilityAdjustment"],
        )
        verified([instant(t) for t in data["TimeUnitStartsUtc"]] == [instant(t) for t in days])
        available = []
        for v in data["ResourceCategoryAvailabilities"]:
            room = v["ResourceCategoryId"]
            if room not in cfg["rooms"]:
                continue
            metrics = v["Metrics"]
            usable, busy, adj = (
                metrics[k] for k in ("UsableResources", "Occupied", "PublicAvailabilityAdjustment")
            )
            verified(
                all(
                    len(xs) == units and all(type(x) is int for x in xs)
                    for xs in (usable, busy, adj)
                )
            )
            if all(
                u - b + min(0, a) > 0 and u > 0 and b >= 0 for u, b, a in zip(usable, busy, adj)
            ):
                available.append(room)
        if not available:
            return []
        verified(len(set(available)) == len(available))
        return self.prices(cfg, query, available)

    def prices(self, cfg, query, available):
        requested = {str(i): room for i, room in enumerate(available)}
        quotes = self.call(
            cfg,
            "reservations/price",
            ServiceId=cfg["service"],
            Reservations=[
                {"Identifier": i, **self.params(cfg, query, room)} for i, room in requested.items()
            ],
        )["ReservationPrices"]
        verified(isinstance(quotes, list) and len(quotes) == len(requested))
        out = []
        for quote in quotes:
            room = requested.pop(quote["Identifier"])
            base, extra = price(quote)
            out.append(
                dict(
                    title=cfg["rooms"][room],
                    room=room,
                    subtotal_minor=base,
                    extra_minor=extra,
                    total_minor=base + extra,
                    currency="GBP",
                    seller="Mews Demo",
                )
            )
        return sorted(out, key=lambda x: x["total_minor"])

    def recheck(self, query, offer, binding):
        cfg, _ = self.profile(binding)
        verified(offer["room"] in cfg["rooms"])
        # Reprice only the selected room. The PMS checks the rate and
        # overbooking atomically when it accepts the reservation.
        (current,) = self.prices(cfg, query, [offer["room"]])
        return current

    def submit(self, row, guard):
        cfg, _ = self.profile(row["binding"])
        # Provisioned once by the demo operator. Never create a real traveller or send email.
        verified(ID.fullmatch(cfg["guest"]))
        params = self.params(cfg, SiteQuery.model_validate(row["query"]), row["selected"]["room"])
        guard()
        self.call(
            cfg,
            "reservations/add",
            ServiceId=cfg["service"],
            SendConfirmationEmail=False,
            CheckOverbooking=True,
            CheckRateApplicability=True,
            Reservations=[
                {
                    **params,
                    "ChannelNumber": row["reference"],
                    "CustomerId": cfg["guest"],
                    "Identifier": row["reference"],
                    "State": "Confirmed",
                }
            ],
        )

    def receipt(self, row):
        cfg, _ = self.profile(row["binding"])
        expected = self.params(cfg, SiteQuery.model_validate(row["query"]), row["selected"]["room"])
        limit = {"Count": 2}
        found = self.call(
            cfg,
            READ,
            ServiceIds=[cfg["service"]],
            AccountIds=[cfg["guest"]],
            ChannelNumbers=[row["reference"]],
            Limitation=limit,
        )
        (item,) = found["Reservations"]
        verified(
            item["ChannelNumber"] == row["reference"]
            and ID.fullmatch(item["Id"])
            and item["ServiceId"] == cfg["service"]
            and item["AccountId"] == cfg["guest"]
            and item["AccountType"] == "Customer"
            and item["State"] == "Confirmed"
            and not item.get("CancelledUtc")
            and item["RateId"] == cfg["rate"]
            and item["RequestedResourceCategoryId"] == expected["RequestedCategoryId"]
            and item["PersonCounts"] == expected["PersonCounts"]
            and type(item["PersonCounts"][0]["Count"]) is int
            and re.fullmatch("[0-9]{1,19}", str(item["Number"]))
            and instant(item["ScheduledStartUtc"]) == instant(expected["StartUtc"])
            and instant(item["ScheduledEndUtc"]) == instant(expected["EndUtc"])
        )
        bill = self.call(
            cfg,
            "orderItems/getAll",
            ServiceOrderIds=[item["Id"]],
            AccountIds=[cfg["guest"]],
            Limitation={"Count": 100},
        )
        lines = bill["OrderItems"]
        verified(lines and len(lines) < 100 and len(lines) == len({x["Id"] for x in lines}))
        amounts = {"SpaceOrder": 0, "CityTax": 0}
        for line in lines:
            amount = line["Amount"]
            verified(
                line["ServiceOrderId"] == item["Id"]
                and line.get("AccountId") == cfg["guest"]
                and line["ServiceId"] == cfg["service"]
                and line["EnterpriseId"] == cfg["enterprise"]
                and not line.get("CanceledUtc")
                and line["Type"] in amounts
                and line["AccountingState"] == "Open"
                and amount["Currency"] == "GBP"
            )
            value = minor(amount["GrossValue"])
            verified(value is not None)
            amounts[line["Type"]] += value
        verified(
            amounts["SpaceOrder"] == row["selected"]["subtotal_minor"]
            and amounts["CityTax"] == row["selected"]["extra_minor"]
            and sum(amounts.values()) == row["selected"]["total_minor"] == row["approved"]
        )
        return {"number": str(item["Number"]), "paid": False}
