"""Intersect complete trips with the calendar, then compare compatible HKD totals."""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from ..flight_booking.timetable import _zone, flight_window, travel_summary
from .availability import AFTER, BEFORE, DAY
from .places import TRANSIT_MINUTES
from ..personal_plans.preferences import matches_brand


def usable_minutes(arrival, departure, airport):
    """Estimated hours in town between 09:00 and 21:00, excluding transfers and airport time."""
    transfer = TRANSIT_MINUTES.get(airport, 70)
    first = arrival + timedelta(minutes=45 + transfer)
    last = departure - timedelta(minutes=150 + transfer)
    total = 0
    day = first.date()
    while day <= last.date():
        begin = max(first, datetime.combine(day, time(9), first.tzinfo))
        end = min(last, datetime.combine(day, time(21), first.tzinfo))
        total += max(0, int((end - begin).total_seconds() // 60))
        day += DAY
    return total


@dataclass(frozen=True)
class Trip:
    batch: object
    fare: dict
    hotel: dict
    out: tuple
    back: tuple
    travel: int
    stops: int
    free: int
    awkward: int

    @property
    def total(self):
        return self.fare["total_minor"] + self.hotel["amount_minor"]

    @property
    def signature(self):
        return (
            self.batch.window.start,
            self.out,
            self.back,
            self.airport,
            self.hotel["hotel"],
            self.hotel.get("room") or "",
            self.hotel.get("board") or "",
            self.hotel.get("refundable_tag") or "",
        )

    @property
    def airport(self):
        return self.fare["outbound"][-1]["destination"]

    @property
    def weekdays(self):
        zone = ZoneInfo(_zone(self.fare["outbound"][0]["origin"]))
        first = self.out[0].astimezone(zone).date()
        last = self.back[1].astimezone(zone).date()
        return sum((first + i * DAY).weekday() < 5 for i in range((last - first).days + 1))

    @property
    def hotel_score(self):
        hotel = self.hotel
        # Discount a high score with sparse reviews. Missing evidence adds no bonus.
        count = hotel.get("reviews") or 0
        rating = hotel.get("rating") or 0
        confidence = count / (count + 80)
        reputation = max(0, min(1, (rating - 6.5) / 3)) * confidence
        distance = hotel.get("area_distance_km", hotel.get("distance_km"))
        location = 0 if distance is None else 1 / (1 + distance / 4)
        return 0.50 * reputation + 0.38 * location + 0.12 * (hotel.get("refundable_tag") == "RFN")

    def view(self, number, tag):
        def leg(items):
            return [
                {
                    "from": v["origin"],
                    "to": v["destination"],
                    "depart": v["departs"],
                    "arrive": v["arrives"],
                    "flight": v["flight"],
                }
                for v in items
            ]

        return {
            "number": number,
            "tag": tag,
            "departure": self.batch.window.start.isoformat(),
            "return_date": self.batch.window.end.isoformat(),
            "outbound": leg(self.fare["outbound"]),
            "inbound": leg(self.fare["inbound"]),
            "air_minor": self.fare["total_minor"],
            "stay_minor": self.hotel["amount_minor"],
            "total_minor": self.total,
            "travel_minutes": self.travel,
            "stops": self.stops,
            "usable_minutes": self.free,
            "transfer_minutes": TRANSIT_MINUTES.get(self.airport, 70),
            "rushed": self.free < self.travel,
            "weekdays": self.weekdays,
            "bag_kg": self.fare.get("checked_bag_kg"),
            "awkward": bool(self.awkward),
            "hotel": {
                k: self.hotel.get(k)
                for k in (
                    "name",
                    "room",
                    "board",
                    "refundable_tag",
                    "rating",
                    "reviews",
                    "distance_km",
                    "area_distance_km",
                )
            },
        }


def qualified(fare, window, request, now):
    if (
        not fare.get("ready")
        or fare.get("currency") != "HKD"
        or fare.get("passenger_count") != request.adults
    ):
        return None
    if type(fare.get("total_minor")) is not int or fare["total_minor"] <= 0:
        return None
    if request.checked_bag_kg and (
        (fare.get("checked_bag_kg") or 0) < request.checked_bag_kg
        or (fare.get("checked_bags") or 0) < request.adults
    ):
        return None
    if not fare.get("outbound") or not fare.get("inbound"):
        return None
    try:
        expiration = datetime.fromisoformat(fare["expires_at"])
        if not expiration.tzinfo or expiration <= now:
            return None
        out, back = flight_window(fare["outbound"]), flight_window(fare["inbound"])
        travel = travel_summary(fare)
        if not out or not back or not travel or out[0] - BEFORE <= now or back[0] <= out[1]:
            return None
        origin, dest = fare["outbound"][0]["origin"], fare["outbound"][-1]["destination"]
        if fare["inbound"][0]["origin"] != dest or fare["inbound"][-1]["destination"] != origin:
            return None
        origin_zone, destination_zone = ZoneInfo(_zone(origin)), ZoneInfo(_zone(dest))
        leave, home = out[0].astimezone(origin_zone), back[1].astimezone(origin_zone)
        arrive, depart = out[1].astimezone(destination_zone), back[0].astimezone(destination_zone)
        if (
            leave.date() != window.start
            or arrive.date() != window.start
            or depart.date() != window.end
        ):
            return None
        if request.latest and home.date() > request.latest:
            return None
        if request.return_by and (home.date(), home.time()) > (
            window.end,
            time.fromisoformat(request.return_by),
        ):
            return None
        if request.max_weekdays is not None:
            away = sum(
                (leave.date() + DAY * i).weekday() < 5
                for i in range((home.date() - leave.date()).days + 1)
            )
            if away > request.max_weekdays:
                return None
        if request.avoid_red_eye and (
            any(t.hour < 6 or t.hour >= 23 for t in (leave, arrive, depart, home))
            or home.date() != depart.date()
            or leave.date() != arrive.date()
        ):
            return None
        minutes = usable_minutes(arrive, depart, dest)
        if minutes < 180:
            return None
        awkward = sum(
            (
                leave.hour < 8,
                arrive.hour >= 21,
                depart.hour < 9,
                home.hour >= 23 or home.hour < 6 or home.date() > window.end,
            )
        )
        return out, back, round(travel[0] / 60), travel[1], minutes, awkward
    except (ValueError, OverflowError, TypeError, KeyError, IndexError, AttributeError):
        return None


def compare(batches, request, busy, now):
    stats = dict(windows=len(batches), flights=0, rooms=0, conflicts=0, eligible=0, rejected=0)
    trips, seen = [], set()
    for batch in sorted(batches, key=lambda b: b.window.start):
        stats["rooms"] += len(batch.hotels)
        stats["flights"] += len(batch.flights)
        for fare in sorted(batch.flights, key=lambda f: f.get("total_minor") or float("inf")):
            data = qualified(fare, batch.window, request, now)
            if not data or (request.nonstop and data[3]):
                stats["rejected"] += 1
                continue
            if busy.clashes(*data[:2]):
                stats["conflicts"] += 1
                continue
            # Prefer a real rest interval if the owner has an early commitment.
            if busy.overlaps(data[1][1] + AFTER, data[1][1] + timedelta(hours=9)):
                data = (*data[:-1], data[-1] + 2)
            for hotel in batch.hotels:
                if request.refundable and hotel.get("refundable_tag") != "RFN":
                    continue
                if type(hotel.get("amount_minor")) is not int or hotel["amount_minor"] <= 0:
                    continue
                option = Trip(batch, fare, hotel, *data)
                # Keep a single, lowest fare for each flight and hotel pair.
                if option.signature in seen:
                    continue
                seen.add(option.signature)
                trips.append(option)
    stats["eligible"] = len(trips)
    if not trips:
        return [], stats
    stats["lowest_minor"] = min(t.total for t in trips)
    if request.budget_hkd:
        trips = [t for t in trips if t.total <= request.budget_hkd * 100]
        if not trips:
            return [], stats
    return ranked(trips, request.preference, pace=request.pace, brand=request.hotel_brand), stats


def next_tradeoff(batches, request, busy, now):
    """Explain one feasible change without weakening the owner's search or making a new call."""
    for name, disabled in (("nonstop", False), ("return_by", None), ("avoid_red_eye", False)):
        if not getattr(request, name):
            continue
        alternatives, _ = compare(batches, request.model_copy(update={name: disabled}), busy, now)
        if alternatives:
            trip = alternatives[0][0]
            return {
                "condition": name,
                "total_minor": trip.total,
                "stops": trip.stops,
                "arrival": trip.fare["inbound"][-1]["arrives"][:16],
            }
    return None


def ranked(trips, preference, *, pace=None, brand=None):
    lowest = min(t.total for t in trips)
    longest = max(t.free for t in trips)
    shortest = min(t.travel for t in trips)

    def schedule(t):
        if pace == "relaxed":
            return (0.28 * t.free / longest + 0.30 * shortest / t.travel
                    + 0.18 / (1 + t.stops) + 0.24 / (1 + t.awkward))
        if pace == "full":
            return 0.80 * t.free / longest + 0.20 * shortest / t.travel
        return (
            0.54 * t.free / longest
            + 0.23 * shortest / t.travel
            + 0.15 / (1 + t.stops)
            + 0.08 / (1 + t.awkward)
        )

    def rank(t):
        price = lowest / t.total
        score = 0.40 * price + 0.40 * schedule(t) + 0.20 * t.hotel_score
        if preference == "price":
            return t.total, -score, t.travel, t.signature
        if preference == "time":
            score = 0.15 * price + 0.77 * schedule(t) + 0.08 * t.hotel_score
        if preference == "comfort":
            score = 0.20 * price + 0.22 * schedule(t) + 0.58 * t.hotel_score
        if matches_brand({"title": t.hotel.get("name")}, brand):
            score += 0.08
        return -score, t.total, t.travel, t.signature

    items = sorted(trips, key=rank)
    best = items[0]
    options = [(best, "recommended")]

    def append(values, key, tag):
        if len(options) >= 3:
            return
        choices = [t for t in values if t.signature not in {o.signature for o, _ in options}]
        if choices:
            options.append((min(choices, key=key), tag))

    if best.total > lowest:
        append((t for t in items if t.total == lowest), rank, "cheaper")
    # If the owner named a neighbourhood, surface a materially closer stay
    # even when the best total favours a hotel near the edge of that area.
    if (reference := best.hotel.get("area_distance_km")) is not None:
        append(
            (
                t
                for t in items
                if (distance := t.hotel.get("area_distance_km")) is not None
                and distance + 0.4 <= reference
            ),
            lambda t: (t.hotel["area_distance_km"], rank(t)),
            "closer",
        )
    append((t for t in items if t.batch.window != best.batch.window), rank, "dates")
    append(
        (t for t in items if t.free > best.free or t.stops < best.stops),
        lambda t: (-schedule(t), t.total),
        "time",
    )
    append((t for t in items if t.hotel["hotel"] != best.hotel["hotel"]), rank, "hotel")
    return options
