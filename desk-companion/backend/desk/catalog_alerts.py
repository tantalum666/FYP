"""A confirmed buyer query can outlive a catalogue page. Seller data cannot."""

from dataclasses import dataclass
from typing import Literal

from .schemas import StrictModel
from .shopify_catalog_provider import CatalogQuery
from .store import DomainError


class Criteria(StrictModel):
    search: CatalogQuery
    language: Literal["en", "zh"]

    def label(self):
        q = self.search
        options = " · ".join(x for x in (q.query, q.color, q.size) if x)
        return f"Shopify · {q.country} · {options} × {q.quantity or 1}"

    def limited(self, ceiling):
        limit = self.search.max_total_minor
        return self.search.model_copy(
            update={
                "max_total_minor": min(ceiling, limit) if limit is not None else ceiling,
            }
        )


@dataclass(frozen=True)
class Candidate:
    scope: tuple
    deadline: float
    criteria: Criteria

    def visible(self, runtime, epoch, version):
        return (
            self.deadline > runtime.shop_catalogue.clock()
            and self.scope[3:] == (epoch, version)
            and self.scope[1] in runtime.voice.conversations.entries
        )


def candidates(runtime, owner, task):
    """Snapshot filters only, before acquiring a store write lock."""
    catalogue = runtime.shop_catalogue
    result = {}
    with catalogue.lock:
        for token, row in reversed(catalogue.rows.items()):
            if (
                row.scope[0] != owner
                or row.scope[2] != task
                or row.deadline <= catalogue.clock()
                or row.query.currency != "HKD"
            ):
                continue
            query = row.query
            if row.test_only:
                query = query.model_copy(update={"test_checkout": True})
            result[token] = Candidate(
                row.scope, row.deadline, Criteria(search=query, language=row.language)
            )
    return result


def criteria(watch):
    try:
        saved = Criteria.model_validate_json(watch["binding"])
        if saved.search.currency == "HKD" and saved.label() == watch["label"]:
            return saved
    except (ValueError, TypeError):
        pass
    raise DomainError("PRICE_WATCH_SOURCE_CHANGED", 409)


def _subtotal(query, offer):
    price = offer.get("amount_minor")
    if (
        offer.get("currency") != "HKD"
        or offer.get("available") is not True
        or type(price) is not int
        or price <= 0
        or not query.within_budget(offer)
    ):
        return None
    return price * (query.quantity or 1)


def check(runtime, approved, guard, ceiling):
    """No order, guest session, persistent offer or seller URL. One bounded page."""
    api = runtime.shop_catalogue.api
    query = approved.limited(ceiling)
    guard()
    page = api.search_page(query, approved.language)
    options = [
        (total, item)
        for item in page.rows
        if (total := _subtotal(query, item["offer"])) is not None
    ]
    for _, candidate in sorted(options, key=lambda pair: pair[0])[:3]:
        guard()
        found = api.inspect(candidate, query, approved.language)
        if not found or found["ids"][1:] != candidate["ids"][1:]:
            continue
        value = _subtotal(query, found["offer"])
        if value is not None:
            return value
    return None


def review(runtime, approved, watch, principal, chat, key, guard):
    # Reopen in the buyer's current conversation with a fresh, bounded query.
    # The usual explicit selection, test-only and checkout checks still apply.
    query = approved.limited(watch["ceiling"])
    guard()
    view = runtime.shop_catalogue.search(principal, chat, query, key, approved.language)
    guard()
    if not any(_subtotal(query, offer) is not None for offer in view["offers"]):
        raise DomainError("PRICE_WATCH_ABOVE_TARGET", 409)
    return view
