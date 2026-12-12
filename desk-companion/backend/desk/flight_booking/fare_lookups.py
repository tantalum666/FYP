"""Run bounded Nuitée fare reads for an already accepted, owner-scoped search."""

from concurrent.futures import ThreadPoolExecutor

from ..store import DomainError
from . import market_search


class FareLookups:
    def __init__(self, service):
        self.service = service
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="alice-fares")
        self.pending = set()
        self.closed = False

    def close(self):
        with self.service.lock:
            self.closed = True
            self.pending.clear()
        self.executor.shutdown(wait=False, cancel_futures=True)

    def start(self, row, owner, chat):
        """Called under the service lock. Polling and reconnects reuse current reads."""
        for index, route in enumerate(row["route_searches"]):
            if route["state"] != "queued":
                continue
            key = (row["id"], row["search_deadline"], index, row["market"].get("checked_bag_kg", 0))
            if self.closed or key in self.pending or len(self.pending) >= 16:
                continue
            self.pending.add(key)
            self.executor.submit(self._lookup, key, owner, chat)

    def _current(self, key, owner, chat):
        ident, deadline, index, weight = key
        if self.closed:
            return None
        row = self.service._read_row(ident, owner, chat, following=True)
        if not row or not row.get("active") or row["state"] != "searching":
            return None
        if (
            row["search_deadline"] != deadline
            or row["market"].get("checked_bag_kg", 0) != weight
            or row["route_searches"][index]["state"] != "queued"
            or row["account_version"] != self.service._account(row).get("version")
        ):
            return None
        return row

    def _lookup(self, key, owner, chat):
        service = self.service
        index = key[2]
        try:
            with service.lock:
                row = self._current(key, owner, chat)
                if not row:
                    return
                request = market_search.MarketFlightRequest.model_validate(row["market"])
                route = row["route_searches"][index]
            try:
                # Only Nuitée's rate endpoints participate. No session cookie,
                # approval token, or payment action leaves the HTTP request.
                result = market_search.lookup_route(service, None, row, request, route)
            except (TypeError, ValueError, KeyError, IndexError, AttributeError):
                result = {
                    **route,
                    "state": "unavailable",
                    "reason": "FLIGHT_SUPPLIER_RECEIPT_UNVERIFIED",
                }
            with service.lock:
                latest = self._current(key, owner, chat)
                if not latest or latest["_follow"] != row["_follow"]:
                    return
                routes = latest["route_searches"]
                routes[index] = result
                market_search.publish(service, None, latest, routes, incremental=True)
        except DomainError as error:
            # Removed chats, sign-out, or a competing review invalidate this read.
            if error.code not in {
                "LIVE_FLIGHT_NOT_FOUND",
                "LIVE_FLIGHT_REVIEW_CHANGED",
                "COMMERCE_FOLLOW_SCOPE_CHANGED",
                "PRIVATE_CONTEXT_HIDDEN",
            }:
                raise
        finally:
            with service.lock:
                self.pending.discard(key)
