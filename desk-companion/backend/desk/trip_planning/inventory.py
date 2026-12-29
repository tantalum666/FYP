"""Parallel, read-only supplier work. Never create a payment or a reservation here."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date
from threading import BoundedSemaphore, Lock

from ..flight_booking.live_fares import LiveFlightQuery
from ..hotel_rates import HotelRateQuery
from ..store import DomainError
from .places import centre, district_centre, kilometres, name_key


@dataclass(frozen=True)
class Window:
    start: date
    end: date


@dataclass
class Batch:
    window: Window
    flights: list
    room_pool: list
    area: str | None = None
    area_centre: tuple | None = None
    hotel_version: str | None = None
    reused: set = field(default_factory=set)
    checked_airports: set[str] = field(default_factory=set)

    @property
    def hotels(self):
        if not self.area:
            return self.room_pool
        # A district is a local filter over the same dated inventory. Switching
        # areas must restore matches excluded by the previous filter, too.
        needle = name_key(self.area)
        found = []
        for room in self.room_pool:
            distance = kilometres(self.area_centre, *room["point"])
            if distance is None:
                if not needle or needle not in room["location_key"]:
                    continue
            elif distance > 2.5:
                continue
            found.append({**room, "area_distance_km": distance})
        return found


def lodging(rates, city, query, guard):
    """Share the bounded destination directory and compare all matching hotels in one request per stay."""
    location = centre(city)
    metadata = {}

    lock = Lock()
    cached = {}

    def choose(directory, allowed):
        for hotel in directory:
            if not isinstance(hotel, dict) or not isinstance(hotel.get("id"), str):
                continue
            key = hotel["id"]
            if key not in allowed or hotel.get("deletedAt"):
                continue
            distance = kilometres(location, hotel.get("latitude"), hotel.get("longitude"))
            if distance is not None and distance > 60:
                continue
            if query.hotel_name:
                tokens = [
                    word
                    for word in name_key(query.hotel_name).split()
                    if word not in ("hotel", "the", "of", "by", "and", "&")
                ]
                if not tokens or not all(word in name_key(allowed[key]) for word in tokens):
                    continue
            rating = hotel.get("rating")
            count = hotel.get("reviewCount")
            if (
                type(rating) not in (int, float)
                or not 0 < rating <= 10
                or type(count) is not int
                or count < 1
            ):
                rating, count = None, None
            address = hotel.get("address")
            address = address[:320] if isinstance(address, str) else ""
            metadata[key] = {
                "distance_km": distance,
                "rating": rating,
                "reviews": count,
                "location_key": name_key(allowed[key] + " " + address),
                "point": (hotel.get("latitude"), hotel.get("longitude")),
            }

        guard()
        return metadata.keys()

    def shortlist(version, discover):
        with lock:
            if cached and version not in cached:
                raise DomainError("APP_CONNECTION_CHANGED", 409)
            if version not in cached:
                guard()
                directory, allowed = discover()
                cached[version] = {i: allowed[i] for i in choose(directory, allowed)}
            return cached[version]

    def search(stay):
        guard()
        version, rows = rates.search(
            stay, sandbox=query.environment == "sandbox", shortlist=shortlist
        )
        return version, [
            {**row, **metadata[row["hotel"]]} for row in rows if row["hotel"] in metadata
        ]

    return search


def room_query(query, city, window):
    return HotelRateQuery(
        city=city.name,
        country=city.country,
        checkin=window.start,
        checkout=window.end,
        nationality=query.nationality,
        adults=query.adults,
        environment=query.environment,
        hotel_name=query.hotel_name,
    )


def air_query(query, origin, airport, window):
    return LiveFlightQuery(
        origin=origin,
        destination=airport,
        departure=window.start.isoformat(),
        return_date=window.end.isoformat(),
        adults=query.adults,
        checked_bags=query.adults if query.checked_bag_kg else 0,
        checked_bag_kg=query.checked_bag_kg or None,
        # Keep the direct and connecting results for comparisons and local refinement.
        nonstop=False,
    )


class Inventory:
    def __init__(self, runtime):
        self.runtime = runtime
        self.slots = BoundedSemaphore(6)

    def _read(self, callback, guard):
        if not self.slots.acquire(timeout=5):
            raise DomainError("TRIP_BUSY", 409)
        try:
            guard()
            result = callback()
            guard()
            return result
        finally:
            self.slots.release()

    def fetch(
        self,
        query,
        city,
        origin,
        destinations,
        windows,
        principal,
        guard,
        progress=None,
        prior=None,
    ):
        live = self.runtime.live_flight_checkouts
        provider = live.nuitee if query.environment == "sandbox" else live.production_rates
        area_centre = district_centre(city, query.area)
        batches = [
            Batch(Window(a, b), [], [], area=query.area, area_centre=area_centre)
            for a, b in windows
        ]
        previous = {b.window: b for b in prior.batches} if prior else {}

        def same(*fields):
            return prior and all(getattr(query, k) == getattr(prior.query, k) for k in fields)

        common = same("destination", "environment", "adults")
        keep_flights = common and same("origin", "checked_bag_kg")
        keep_rooms = common and same("nationality", "hotel_name")
        rooms = lodging(self.runtime.hotel_rates, city, query, guard)
        jobs = {}
        faults = set()
        # Only per-request threads, no background worker or retries. Read-only
        # calls may finish late but cannot mutate files, a card, or the calendar.
        pool = ThreadPoolExecutor(max_workers=6, thread_name_prefix="trip-rates")
        try:
            for batch in batches:
                stay = room_query(query, city, batch.window)
                cached = previous.get(batch.window)
                if cached and keep_rooms and cached.room_pool and cached.hotel_version:
                    provider.require_account(cached.hotel_version)
                    batch.room_pool, batch.hotel_version = cached.room_pool, cached.hotel_version
                    batch.reused.add("hotel")
                else:
                    jobs[pool.submit(self._read, lambda q=stay: rooms(q), guard)] = (batch, "hotel", None)
                if cached and keep_flights and cached.flights:
                    for fare in cached.flights:
                        provider.require_account(fare["account_version"])
                    # Each airport is a separate read. Adding missing fares
                    # must not mutate an older card or repeat a successful call.
                    batch.flights = list(cached.flights)
                    batch.checked_airports.update(cached.checked_airports)
                    batch.reused.add("flight")
                for airport in destinations:
                    if airport in batch.checked_airports:
                        continue
                    request = air_query(query, origin, airport, batch.window)
                    jobs[
                        pool.submit(
                            self._read,
                            lambda q=request: provider.search(q, principal=principal),
                            guard,
                        )
                    ] = (batch, "flight", airport)

            pending = set(jobs)
            try:
                for future in as_completed(jobs, timeout=36):
                    pending.remove(future)
                    batch, kind, airport = jobs[future]
                    try:
                        if kind == "hotel":
                            batch.hotel_version, batch.room_pool = future.result()
                        else:
                            batch.flights.extend(future.result()["offers"])
                            batch.checked_airports.add(airport)
                    except (
                        DomainError,
                        ValueError,
                        KeyError,
                        TypeError,
                        AttributeError,
                        OSError,
                        RuntimeError,
                    ):
                        faults.add(kind)
                    guard()
                    if pending and progress:
                        progress(
                            sum(len(b.flights) for b in batches),
                            sum(len(b.hotels) for b in batches),
                            len(jobs) - len(pending),
                            len(jobs),
                        )
            except TimeoutError:
                for job in pending:
                    job.cancel()
                    faults.add(jobs[job][1])
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        guard()
        return batches, faults
