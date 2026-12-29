"""Keep buyer-scoped catalogue offers in memory until their short merchant-data expiry."""

from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import timedelta
import hashlib
import re
from threading import RLock, Timer
import time
import unicodedata

from .calendar import iso
from .personal_plans.preferences import matches_brand, shopping_defaults
from .conversation import Conversations
from .shop_guest_checkout import CheckoutChoice, GuestReference, ShopGuestCheckout
from .shopify_test_orders import ShopifyTestOrders, TestCheckoutChoice
from .shopify_catalog_provider import MAX_OFFERS, CatalogQuery, GlobalCatalog
from .shopify_comparison import compare_offers, comparison_message, first_page
from .store import DomainError, encode
from .turn_activity import note_tool

LIFETIME = 9 * 60
# Bound the in-memory review for this one short-lived query, including pages
# with zero exact matches. Neither value describes the size of Shopify's index.
MAX_PAGES = 32


@dataclass
class Search:
    scope: tuple
    query: CatalogQuery
    language: str
    rows: list
    checked: str
    expires: str
    deadline: float
    scanned: int
    cursor: str | None
    seen_cursors: set = field(default_factory=set)
    limited: bool = False
    guests: dict = field(default_factory=dict)
    test_checkouts: dict = field(default_factory=dict)
    last_guest: tuple[int, int] | None = None
    checked_offer: dict | None = None
    inspection: int = 0
    verified: dict = field(default_factory=dict)
    test_only: bool = False
    replaces: str | None = None

    def withdraw(self, number):
        self.inspection += 1
        self.checked_offer = None
        self.verified[number] = {**self.rows[number - 1]["offer"], "available": None}

    def use_test_checkout(self):
        # Narrow this list's checkout permissions, without changing the query
        # that identifies a retry of the original catalogue read.
        self.test_only = True
        self.guests.clear()
        self.last_guest = None
        if self.checked_offer:
            self.checked_offer.pop("checkout_url", None)
            self.checked_offer.update(guest_checkout_available=False, existing_quantity=None)


class ShopCatalogue:
    def __init__(self, runtime, *, clock=time.monotonic):
        self.runtime = runtime
        self.clock = clock
        self.api = GlobalCatalog()
        self.guest = ShopGuestCheckout()
        self.dev_orders = ShopifyTestOrders(runtime)
        self.rows = OrderedDict()
        self.lock = RLock()
        self.timer = None

    def _scope(self, principal, chat):
        if (
            not chat
            or not principal
            or Conversations.owner(principal) != chat.owner
            or self.runtime.voice.conversations.entries.get(chat.id) is not chat
        ):
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        with self.runtime.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            epoch = db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]
            return (
                chat.owner,
                chat.id,
                chat.task_id,
                epoch,
                self.runtime.store.settings(db)["version"],
            )

    def _prune(self):
        with self.lock:
            now = self.clock()
            self.rows = OrderedDict((k, v) for k, v in self.rows.items() if v.deadline > now)
            if self.timer:
                self.timer.cancel()
                self.timer = None
            if self.rows:
                delay = max(0.02, min(v.deadline for v in self.rows.values()) - now)
                self.timer = Timer(delay, self._prune)
                self.timer.daemon = True
                self.timer.start()

    def close(self):
        with self.lock:
            if self.timer:
                self.timer.cancel()
                self.timer = None
            self.rows.clear()

    def forget(self, principal, chat):
        owner = Conversations.owner(principal)
        with self.lock:
            self.rows = OrderedDict(
                (k, v) for k, v in self.rows.items() if v.scope[:2] != (owner, chat)
            )
            self._prune()

    def _snapshot(self, token, record):
        offers = [{"number": n, **record.verified.get(n, row["offer"])} for n, row in enumerate(record.rows, 1)]
        if record.query.unit_limit() is not None:
            for offer in offers:
                offer["within_budget"] = record.query.within_budget(offer)
        return {
            "token": token,
            **({"replaces": record.replaces} if record.replaces else {}),
            "query": {**record.query.model_dump(exclude_none=True),
                      **({"test_checkout": True} if record.test_only else {})},
            "observed_at": record.checked,
            "expires": record.expires,
            "scanned": record.scanned,
            "page": 1 + len(record.seen_cursors),
            **({"test_store_connected": self.dev_orders.enabled} if record.test_only else {}),
            "has_more": bool(record.cursor) and not record.limited,
            "limited": record.limited,
            **(
                {"guest_draft": {"number": record.last_guest[0], "quantity": record.last_guest[1]}}
                if record.last_guest
                else {}
            ),
            "offers": offers,
            "comparison": compare_offers(offers, record.query.currency, record.query.quantity or 1),
            **({"checked_offer": record.checked_offer} if record.checked_offer else {}),
        }

    def search(self, principal, chat, query, operation, language, *, brand=None, previous=None):
        scope = self._scope(principal, chat)
        token = hashlib.sha256(encode(["public-shop", scope, operation]).encode()).hexdigest()[:32]
        with self.lock:
            if (record := self.rows.get(token)) and record.deadline > self.clock():
                if record.query != query:
                    raise DomainError("OPERATION_ID_CONFLICT", 409)
                return self._snapshot(token, record)
        started = self.clock()
        now = self.runtime.store.clock()
        page = self.api.search_page(query, language)
        rows = page.rows
        if brand:
            rows = sorted(rows, key=lambda r: not (
                matches_brand(r["offer"], brand) and r["offer"].get("available") is True
                and r["offer"].get("currency") == query.currency and query.within_budget(r["offer"])
            ))
        rows = first_page(rows, query)
        if self._scope(principal, chat) != scope:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        entry = Search(
            scope,
            query,
            language,
            rows[:MAX_OFFERS],
            iso(now),
            iso(now + timedelta(seconds=LIFETIME)),
            started + LIFETIME,
            page.scanned,
            page.cursor,
            test_only=query.test_checkout is True,
            limited=len(rows) > MAX_OFFERS or (len(rows) == MAX_OFFERS and bool(page.cursor)),
        )
        with self.lock:
            if entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            # A delayed duplicate initial read must never overwrite a later
            # page, selected variant or checkout belonging to the same query.
            if (prior := self.rows.get(token)) and prior.deadline > self.clock():
                if prior.query != query or prior.scope != scope:
                    raise DomainError("OPERATION_ID_CONFLICT", 409)
                return self._snapshot(token, prior)
            # Retire an unselected list only after a successful replacement.
            # Never remove the route to an order already started on that list.
            old = self.rows.get(previous)
            variant = {"quantity", "size", "color"}
            if (old and old.scope == scope and previous != token
                    and not old.checked_offer and not old.test_checkouts and not old.guests
                    and old.query != query
                    and old.test_only == bool(query.test_checkout)
                    and old.query.model_dump(exclude=variant) == query.model_dump(exclude=variant)):
                entry.replaces = previous
                del self.rows[previous]
            self.rows[token] = entry
            if len(self.rows) > 32:
                self.rows.popitem(last=False)
            self._prune()
            return self._snapshot(token, entry)

    def more(self, principal, chat, token, after_page):
        """Append once. Only the desk holds Shopify's cursor and original filters."""
        scope = self._scope(principal, chat)
        with self.lock:
            entry = self.rows.get(token)
            if not entry or entry.scope != scope or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            current = len(entry.seen_cursors) + 1
            if not 1 <= after_page <= current:
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            cursor = entry.cursor
            if not cursor or entry.limited or after_page < current:
                return self._snapshot(token, entry)
        page = self.api.search_page(entry.query, entry.language, cursor)
        if self._scope(principal, chat) != scope:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        with self.lock:
            if self.rows.get(token) is not entry or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if entry.cursor != cursor:
                return self._snapshot(token, entry)
            if page.cursor in entry.seen_cursors:
                raise DomainError("SHOPIFY_CATALOG_UNVERIFIED", 502)
            shown = {row["ids"][1:] for row in entry.rows}
            new = [row for row in page.rows if row["ids"][1:] not in shown]
            room = MAX_OFFERS - len(entry.rows)
            entry.rows.extend(new[:room])
            entry.scanned += page.scanned
            entry.seen_cursors.add(cursor)
            entry.cursor = page.cursor
            entry.limited = len(new) > room or bool(page.cursor and (
                len(entry.rows) == MAX_OFFERS or len(entry.seen_cursors) + 1 >= MAX_PAGES
            ))
            return self._snapshot(token, entry)

    def read(self, principal, chat, token):
        scope = self._scope(principal, chat)
        with self.lock:
            row = self.rows.get(token)
            if not row or row.scope != scope or row.deadline <= self.clock():
                return None
            return self._snapshot(token, row)

    def review_test(self, principal, chat, token, expected_number):
        scope = self._scope(principal, chat)
        with self.lock:
            row = self.rows.get(token)
            if not row or row.scope != scope or row.deadline <= self.clock():
                return None
            row.use_test_checkout()
            # The delegate can echo the selected position, but a conflicting
            # number cannot make a different seller's draft eligible.
            if expected_number and row.checked_offer and row.checked_offer["number"] != expected_number:
                row.checked_offer = None
            return self._snapshot(token, row)

    def resize_selection(self, principal, chat, token, number, count):
        """Keep the displayed order and original expiry, then recheck the exact SKU."""
        scope = self._scope(principal, chat)
        with self.lock:
            row = self.rows.get(token)
            if (not row or row.scope != scope or row.deadline <= self.clock()
                    or not 1 <= number <= len(row.rows) or row.test_checkouts or row.guests
                    or type(count) is not int or not 1 <= count <= (20 if row.test_only else 99)):
                return None
            # Clearing old handles blocks stale clicks. A draft or checkout
            # reference cannot be copied to a different subtotal.
            query = row.query.model_copy(update={"quantity": count})
            changed = replace(row, query=query, guests={}, last_guest=None, checked_offer=None,
                              test_checkouts={}, verified=row.verified.copy(), replaces=token)
            new = hashlib.sha256(encode(["shop-resize", token, number, count]).encode()).hexdigest()[:32]
            self.rows.pop(token)
            self.rows[new] = changed
            return new

    def inspect(self, principal, chat, token, number):
        scope = self._scope(principal, chat)
        with self.lock:
            entry = self.rows.get(token)
            if not entry or entry.scope != scope or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if not 1 <= number <= len(entry.rows):
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            selected = entry.rows[number - 1]
            entry.inspection += 1
            inspection = entry.inspection
            entry.checked_offer = None
        latest = self.api.inspect(selected, entry.query, entry.language)
        if self._scope(principal, chat) != scope:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        with self.lock:
            if self.rows.get(token) is not entry or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if entry.inspection != inspection:
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            if latest is None:
                entry.withdraw(number)
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            offer = dict(latest["offer"])
            unit_ok = entry.query.max_unit_minor is None or (
                offer["currency"] == entry.query.currency
                and offer["amount_minor"] <= entry.query.max_unit_minor
            )
            under = entry.query.within_budget(offer)
            # Keep original numbering and price-change evidence. Future comparisons
            # must use the latest stock and price without copying checkout URLs.
            entry.verified[number] = {**offer, "within_budget": under}
            if not entry.test_only and latest["checkout"] and entry.query.quantity in (None, 1) and offer["available"] is True and under:
                offer["checkout_url"] = latest["checkout"]
            checked = {
                "number": number,
                **offer,
                "expires": entry.expires,
                "checked_at": iso(self.runtime.store.clock()),
                "price_changed": (offer["amount_minor"], offer["currency"])
                != (selected["offer"]["amount_minor"], selected["offer"]["currency"]),
                "within_unit_budget": unit_ok,
                "within_budget": under,
                "existing_quantity": entry.last_guest[1]
                if entry.last_guest and entry.last_guest[0] == number
                else None,
                "test_checkout_available": bool(
                    self.dev_orders.enabled and offer["available"] is True and under
                    and offer["amount_minor"] > 0 and (entry.query.quantity or 1) <= 20
                ),
                **({"test_order": entry.test_checkouts[number]} if number in entry.test_checkouts else {}),
                "guest_checkout_available": bool(
                    not entry.test_only and latest["domain"]
                    and latest["domain"] == selected["domain"]
                    and offer["available"] is True
                    and under
                ),
            }
            entry.checked_offer = checked
            return {**checked, "comparison": self._snapshot(token, entry)["comparison"]}

    def _recheck(self, token, entry, number, choice, inspection):
        """Both checkouts must still refer to the item the buyer reviewed."""
        selected = entry.rows[number - 1]
        latest = self.api.inspect(selected, entry.query, entry.language)
        with self.lock:
            if self.rows.get(token) is not entry or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if inspection != entry.inspection:
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            # A first guest request can refer directly to the original list.
            # Once any review begins, only its current completed item is valid.
            approved = entry.checked_offer if inspection else selected["offer"]
            if (not approved or approved.get("number", number) != number
                    or approved["available"] is not True
                    or (choice.unit_minor, choice.currency) != (approved["amount_minor"], approved["currency"])
                    or not entry.query.within_budget(approved, choice.quantity)):
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            # A merchant can change a size, variant or product without
            # changing the identifier, price, or its own account.
            if (not latest or latest["ids"][1:] != selected["ids"][1:]
                    or latest["domain"] != selected["domain"]
                    or latest["offer"]["available"] is not True
                    or any(latest["offer"].get(k) != approved.get(k)
                           for k in ("title", "variant", "seller", "options", "amount_minor", "currency"))):
                entry.withdraw(number)
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            return latest

    def test_checkout(self, principal, chat, token, number, choice=None):
        scope = self._scope(principal, chat)
        with self.lock:
            entry = self.rows.get(token)
            if not entry or entry.scope != scope or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            checked = entry.checked_offer
            if (not checked or checked["number"] != number or not checked["test_checkout_available"]):
                raise DomainError("SHOPIFY_TEST_REVIEW_REQUIRED", 409)
            inspection = entry.inspection
            previous = entry.test_checkouts.get(number)
            if choice is not None:
                if (not choice.confirm_test_draft or choice.checked_at != checked["checked_at"]
                        or choice.quantity != (entry.query.quantity or 1)
                        or choice.unit_minor != checked["amount_minor"] or choice.currency != checked["currency"]):
                    raise DomainError("SHOPIFY_TEST_REVIEW_REQUIRED", 409)
                entry.use_test_checkout()

        def guard(*, reserved=None):
            if self._scope(principal, chat) != scope:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
            with self.lock:
                if self.rows.get(token) is not entry or entry.deadline <= self.clock():
                    raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
                if entry.checked_offer is not checked:
                    raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
                if reserved:
                    entry.test_checkouts[number] = checked["test_order"] = reserved

        if choice is None:
            if not previous:
                raise DomainError("SHOP_CHECKOUT_NOT_OPEN", 404)
            result = self.dev_orders.read(principal, chat, previous, guard)
        else:
            self._recheck(token, entry, number, choice, inspection)
            guard()
            result = self.dev_orders.start(principal, chat, token, number, choice, guard)
        guard()
        return result

    def checkout(self, principal, chat, token, number, quantity, *, choice=None):
        scope = self._scope(principal, chat)
        with self.lock:
            entry = self.rows.get(token)
            if not entry or entry.scope != scope or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if entry.test_only or not 1 <= number <= len(entry.rows) or not 1 <= quantity <= 20:
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            selected = entry.rows[number - 1]
            inspection = entry.inspection
            ref = entry.guests.get((number, quantity))
            if ref and ref.busy:
                raise DomainError("SHOP_CHECKOUT_BUSY", 409)
            if choice is None and (not ref or not ref.checkout_id):
                raise DomainError("SHOP_CHECKOUT_NOT_OPEN", 404)
            fresh = ref is None
            if fresh:
                ref = entry.guests[number, quantity] = GuestReference()
            ref.busy = True

        def guard():
            if self._scope(principal, chat) != scope:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
            with self.lock:
                if self.rows.get(token) is not entry or entry.deadline <= self.clock():
                    raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)

        try:
            if ref.checkout_id:
                ident, data = self.guest.read(selected, quantity, ref.checkout_id)
            else:
                latest = self._recheck(token, entry, number, choice, inspection)
                guard()
                with self.lock:
                    if entry.test_only or not selected["domain"] or entry.inspection != inspection:
                        raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
                    fresh = False  # Retain the original key even if the merchant response is lost.
                    entry.last_guest = number, quantity
                ident, data = self.guest.create(latest, quantity, entry.query.country, ref.key)
            guard()
            with self.lock:
                if entry.test_only:
                    raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
                ref.checkout_id = ident
                entry.last_guest = number, quantity
            return {**data, "expires": entry.expires}
        finally:
            with self.lock:
                ref.busy = False
                if fresh and entry.guests.get((number, quantity)) is ref:
                    entry.guests.pop((number, quantity))


_DIRECT = re.compile(
    r"^(?:查(?:一下)?真实商品|查(?:一下)?真實商品|搜索真实商品|搜尋真實商品|(?:请|請|帮我|幫我)?(?:在|用)\s*shopify(?:\s*商品目录|\s*商品目錄)?\s*(?:查找|搜索|搜尋|查|找)|(?:search|browse)\s+(?:the\s+)?shopify(?:\s+catalog)?\s+(?:for\s+)?)\s*[:：]?\s*(.+)$",
    re.I,
)
_SHOP_WORD = re.compile(
    r"[买買]|购物|購物|商品|[产產]品|下单|下單|比价|比價|零售|\b(?:buy|shopping|retail|products?|store|items?)\b",
    re.I,
)
_REAL = re.compile(
    r"真[实實]|官[网網]|[实實][际際]售[价價]|不要.{0,5}(?:沙盒|[测測][试試])|\breal\b|\bofficial\b|shopify",
    re.I,
)
_OTHER = re.compile(
    r"https?://|(?:amazon|ebay|hktvmall|taobao|tmall|apple store)\b|京[东東]|淘[宝寶]|天[猫貓]|美[团團]",
    re.I,
)
_TEST_SHOP = re.compile(
    r"(?:测试|測試|沙[盒箱])(?:商?店|商品|文具包|纸巾|紙巾)|沙[盒箱](?:购物|購物)"
    r"|\b(?:sandbox|test) (?:shop|store|cart|basket)\b"
    r"|\bFYP-(?:QA|CLASS)-[A-Z0-9-]+\b",
    re.I,
)
_SKIP_TEST_SHOP = re.compile(
    r"(?:不要|不用|[别別]|唔好).{0,4}(?:测试|測試|沙[盒箱]|模拟|模擬)"
    r"|\b(?:skip|avoid|(?:do not|don.t) use) (?:the )?(?:test|sandbox)\b",
    re.I,
)


def direct_keywords(message):
    match = _DIRECT.fullmatch(unicodedata.normalize("NFKC", message).strip().rstrip("。!?！？"))
    return match[1].strip() if match else None


def seller_intent(message):
    words = unicodedata.normalize("NFKC", message)
    if re.search(r"机票|機票|航班|机场|機場|\b(?:flights?|airfare|airports?)\b", words, re.I):
        return None
    if re.search(r"退款|物流|订单状态|訂單狀態|\b(?:refund|tracking|order status)\b", words, re.I):
        return None
    if not _SHOP_WORD.search(words) or re.search(
        r"(?:不要|不用|別|别|唔好).{0,4}(?:真[实實]|官[网網]|shopify)|(?:do not|don.t) (?:use |search )?(?:real|shopify)",
        words,
        re.I,
    ):
        return None
    if _OTHER.search(words):
        return "named"
    if _REAL.search(words):
        return "catalogue"
    return None


def test_shop_requested(message):
    words = unicodedata.normalize("NFKC", message)
    return not _SKIP_TEST_SHOP.search(words) and bool(_TEST_SHOP.search(words))


def recent_test_shop(turns):
    # Recent mode choices inform the model. Only a fresh explicit test request
    # suppresses the public catalogue for the current turn.
    for item in [turn for turn in turns if turn.get("role") == "user"][:3]:
        words = item.get("body", item.get("text", ""))
        if _SKIP_TEST_SHOP.search(words) or seller_intent(words):
            return False
        if test_shop_requested(words):
            return True
    return False


def catalogue_reply(view, message, *, start_at=None, show_test=False):
    # The next turn can refer to this displayed position, not a recomputed
    # recommendation or a variant guessed by the model.
    pick = view.get("comparison", {}).get("value_pick") if not view.get("checked_offer") else None
    return {
        "kind": "real_shop_catalog",
        "mode": "local",
        "saved": False,
        "message": message,
        "catalog_handle": {
            **{k: view[k] for k in ("token", "query", "observed_at", "expires")},
            **({"replaces": view["replaces"]} if view.get("replaces") else {}),
            **({"suggested_number": pick["number"]} if pick else {}),
            **({"start_at": start_at} if start_at else {}),
            **({"show_test": True} if show_test else {}),
        },
    }


def review_selection(runtime, principal, chat, token, choice, zh, *, number, quantities, suggestion, test):
    """Resolve a reference against the originating list before changing quantity."""
    from .offer_review import OfferChoice

    catalog = runtime.shop_catalogue
    view = (catalog.review_test(principal, chat, token, number) if test
            else catalog.read(principal, chat, token))
    if not view:
        return {"kind": "clarify", "mode": "local", "saved": False, "message":
                "这组报价已过期，请重新查价。" if zh else "These offers expired. Check prices again."}
    if choice.product_reference == "recommendation":
        current = view["comparison"].get("value_pick", {}).get("number")
        if not suggestion or suggestion != current or (number and number != suggestion):
            return catalogue_reply(view, "这组报价没有可确认的原推荐，请按序号选一款。" if zh else
                                   "I can't confirm the earlier recommendation. Choose an option by number.")
        number = suggestion
    if not number:
        number = (view.get("checked_offer") or {}).get("number")
    if not number or number > len(view["offers"]):
        return catalogue_reply(view, "请告诉我要核对第几款。" if zh else "Which option should I check?")
    if quantities and quantities != {view["query"].get("quantity") or 1}:
        changed = catalog.resize_selection(
            principal, chat, token, number, next(iter(quantities)) if len(quantities) == 1 else None
        )
        if not changed and (view.get("checked_offer") or {}).get("test_order"):
            return catalogue_reply(view, "这款已有测试草稿，请到购买记录核验原单。数量未更改。" if zh else
                                   "Check the original test draft in Purchases. Its quantity hasn't changed.")
        if not changed:
            return catalogue_reply(view, "请核对已有草稿和数量。测试付款一次可选 1 至 20 件。" if zh else
                                   "Check the existing draft and quantity. Test checkout accepts 1 to 20 units.")
        token = changed
    # Recheck the merchant, price and exact variant. This cannot submit a draft.
    resolved = OfferChoice(category="product", action="inspect", number=number)
    return review_option(runtime, principal, chat, token, resolved, zh)


def review_option(runtime, principal, chat, token, choice, zh):
    def clarify(message):
        return {"kind": "clarify", "mode": "local", "saved": False, "message": message}

    catalogue = runtime.shop_catalogue
    view = (catalogue.review_test(principal, chat, token, choice.number) if choice.action == "test_checkout"
            else catalogue.read(principal, chat, token))
    if not view:
        return clarify("这组商品报价已过期，请在原卡查询当前售价。" if zh else
                       "These offers expired. Check current prices on the original card.")
    if choice.action == "compare":
        # Asking for advice should compare more than the first few returned
        # hits. Keep the first search fast and never replace its numbering.
        warning = ""
        if (view["has_more"] and view["page"] == 1 and view["comparison"]["priced"] < 10
                and not view.get("checked_offer") and not view.get("guest_draft")):
            try:
                view = catalogue.more(principal, chat, token, view["page"])
            except DomainError as error:
                if error.code not in {"SHOPIFY_RATE_LIMIT", "SHOPIFY_CATALOG_UNAVAILABLE", "SHOPIFY_CATALOG_UNVERIFIED"}:
                    raise
                warning = ("下一批暂时读不到，先比较原来的报价。" if zh
                           else "I couldn't load the next batch. Comparing the original offers. ")
        return catalogue_reply(view, warning + comparison_message(view, zh))
    if choice.action == "test_checkout":
        if not catalogue.dev_orders.enabled:
            return catalogue_reply(view, dev_unavailable(zh))
        checked = view.get("checked_offer")
        if not checked:
            return catalogue_reply(view, "请先选一款要测试的商品，可以直接说序号。" if zh else
                                   "Which item should I check? You can say the option number.")
        if not checked["test_checkout_available"]:
            return catalogue_reply(view, "请先核对商品的库存、数量和预算。" if zh else
                                   "Check availability, quantity and budget first.")
        return catalogue_reply(view, "请在所选商品下核对测试小计，再到 Shopify 开发店完成测试。" if zh else
                               "Review the test subtotal below the item and continue in the Shopify dev store.",
                               show_test=True)
    if choice.action == "more":
        if not view["has_more"]:
            return catalogue_reply(view, "这一组已查完，可以换个关键词或规格。" if zh else
                                   "No further pages for this list. Try a different keyword or option.")
        before = len(view["offers"])
        try:
            view = catalogue.more(principal, chat, token, view["page"])
        except DomainError as error:
            if error.code not in {"SHOPIFY_RATE_LIMIT", "SHOPIFY_CATALOG_UNAVAILABLE", "SHOPIFY_CATALOG_UNVERIFIED"}:
                raise
            return catalogue_reply(view, "这次没能读到下一页，原来的报价还在。" if zh else
                                   "I couldn't load the next page. Your earlier offers are still here.")
        count = len(view["offers"])
        return catalogue_reply(view, (
            f"又找到 {count - before} 个符合条件的选项，已查到 {count} 个。之前的序号不变。" if zh else
            f"Added {count - before} matches, {count} so far. Earlier numbers are unchanged."
        ), start_at=before + 1 if count > before else None)
    count = len(view["offers"])
    if choice.action == "inspect":
        number = choice.number
    else:
        winners = view["comparison"].get(choice.action, [])
        if len(winners) != 1 or (choice.action == "lowest_price"
                                 and view["comparison"]["priced"] != view["comparison"]["count"]):
            return catalogue_reply(view, comparison_message(view, zh))
        number = winners[0]
    if not number or number > count:
        return catalogue_reply(view, f"这次有 {count} 款，请按列表序号选择。" if zh else
                               f"There are {count} offers. Choose a number from the list.")
    started = time.monotonic()
    try:
        offer = catalogue.inspect(principal, chat, token, number)
    except DomainError as error:
        if not error.code.startswith("SHOPIFY_"):
            raise
        note_tool("shopify_variant", error.code, duration_ms=round((time.monotonic()-started)*1000))
        return clarify("商家暂时无法核实这款商品，请查新报价。" if zh else
                       "I couldn’t verify this variant with the seller. Check current prices.")
    note_tool("shopify_variant", "ok", duration_ms=round((time.monotonic()-started)*1000))
    if offer["available"] is not True or not offer["within_budget"]:
        message = "这款商品目前缺货、库存待核实或超出预算。" if zh else "This variant is unavailable, unverified or over budget."
    elif offer["price_changed"]:
        message = "商家更新了这款的价格，请核对新报价。" if zh else "The seller’s price changed. Review the new quote."
    elif view["query"].get("test_checkout"):
        if not catalogue.dev_orders.enabled:
            message = (f"第 {number} 款的商家、规格和单价已核对。" if zh else
                       f"Option {number} is verified. ") + dev_unavailable(zh)
        elif offer["test_checkout_available"]:
            message = (f"第 {number} 款已核价，可以在这张卡里创建 Shopify 测试草稿。" if zh else
                       f"Option {number} is verified. Review its Shopify test draft here.")
            return catalogue_reply(view, message, show_test=True)
        else:
            message = ("开发店仅支持单次测试 1 到 20 件正价商品。" if zh else
                       "Test checkout takes 1–20 units of an item with a positive price.")
    else:
        message = f"已核对第 {number} 款的商家、规格和单价，下一步核对结账总价。" if zh else f"Option {number} is verified. Check the seller’s checkout total next."
    return catalogue_reply(view, message)


def dev_unavailable(zh):
    return ("Shopify 开发店还没接通，暂时不能测试付款。没有向商家下单。" if zh else
            "The Shopify dev store isn't connected for test payments yet. No order was placed.")


def present(runtime, principal, chat, key, query, language, *, voice_turn=None, words=""):
    from . import catalog_keywords, offer_review
    from .conversation import preceding_user

    query = CatalogQuery.model_validate(query)
    if (runtime.shop_orders.shopify_only and chat and not chat.attachment_ids
            and not _SKIP_TEST_SHOP.search(words)
            and catalog_keywords.practice(preceding_user(chat, voice_turn).get("text", ""))):
        # An answer to "what would you like to test?" starts a real lookup,
        # never an invoice from a live seller. It is not a global preference.
        query = query.model_copy(update={"test_checkout": True})
    ref = (offer_review.spoken_offer(chat, voice_turn) or offer_review.previous(chat, voice_turn)
           if chat and not chat.attachment_ids else None)
    # A delegated change of payment mode may arrive as the same search with
    # test_checkout set. Keep the exact variant and numbering on the desk.
    if query.test_checkout and chat and not chat.attachment_ids:
        if ref and ref[0] == "product":
            current = runtime.shop_catalogue.read(principal, chat, ref[1])
            if current and not current["query"].get("test_checkout") and (
                CatalogQuery.model_validate({**current["query"], "test_checkout": True}) == query
            ):
                switch = offer_review.OfferChoice(category="product", action="test_checkout")
                return review_option(runtime, principal, chat, ref[1], switch, language == "zh")
    try:
        applied = {}
        if chat and not chat.attachment_ids and runtime.personal_context.visible(principal):
            from .preference_scope import another_buyer, opted_out
            skip = bool(query.skip_defaults or opted_out(words) or another_buyer(words))
            query, applied = shopping_defaults(() if skip else runtime.memory.active_facts(), query, words)
            # Keep the decision, never the recipient, on this search. A
            # quantity-only continuation must not reapply the owner's size.
            if skip:
                query = query.model_copy(update={"skip_defaults": True})
        else:
            query = query.model_copy(update={"skip_defaults": None})
        view = runtime.shop_catalogue.search(principal, chat, query, key, language,
                **({"previous": ref[1]} if ref and ref[0] == "product" else {}),
                **({"brand": applied["brand"]} if applied.get("brand") else {}))
    except DomainError as error:
        if error.code not in {
            "SHOPIFY_CATALOG_UNAVAILABLE",
            "SHOPIFY_CATALOG_UNVERIFIED",
            "SHOPIFY_RATE_LIMIT",
        }:
            raise
        return {
            "kind": "clarify",
            "mode": "local",
            "saved": False,
            "error": error.code,
            "message": (
                "Shopify 目前未返回可核实的商品报价。可以稍后重新查询。"
                if language == "zh"
                else "Shopify has not returned a verified offer. You can search again."
            ),
        }
    count = len(view["offers"])
    message = (
        f"这批 Shopify 商品中有 {count} 个符合条件的选项。"
        if language == "zh"
        else f"I found {count} matches in this batch of Shopify products."
    )
    if not count:
        message = (
            "这批 Shopify 商品里还没找到符合条件的在售款式。"
            if language == "zh"
            else "This Shopify search did not verify an available variant that matches."
        )
    if view["has_more"]:
        message += "可以继续查下一批。" if language == "zh" else "More results are available."
    if view["query"].get("test_checkout"):
        if not runtime.shop_catalogue.dev_orders.enabled:
            message += (" " if language != "zh" else "") + dev_unavailable(language == "zh")
        elif count:
            message += ("选好后可以在开发店测试付款。" if language == "zh" else
                        " Choose one to try payment in the dev store.")
    if applied:
        summary = " · ".join(str(x) for x in applied.values())
        message = (f"已参考你的偏好（{summary}）。" if language == "zh" else
                   f"Using your saved preferences ({summary}). ") + message
    return catalogue_reply(view, message)


def routes(runtime, authenticated):
    from fastapi import APIRouter, Depends, Request
    from fastapi.responses import JSONResponse

    router = APIRouter(
        prefix="/api/assistant/shopify-catalog", dependencies=[Depends(authenticated)]
    )

    def authorized(token, request, principal, conversation_id):
        who = {**principal, "session": request.cookies.get("desk_companion_session")}
        runtime.personal_context.require_visible(who)
        chat = runtime.voice.conversations.entries.get(conversation_id)
        if (
            not chat
            or chat.owner != Conversations.owner(who)
            or not re.fullmatch("[a-f0-9]{32}", token)
        ):
            raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
        return who, chat

    def response(value):
        if not value:
            raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
        return JSONResponse(
            value, headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}
        )

    def access(token, request, principal, conversation_id, number=None):
        who, chat = authorized(token, request, principal, conversation_id)
        value = (
            runtime.shop_catalogue.read(who, chat, token)
            if number is None
            else runtime.shop_catalogue.inspect(who, chat, token, number)
        )
        return response(value)

    @router.get("/{token}")
    def listing(
        token: str, conversation_id: str, request: Request, principal=Depends(authenticated)
    ):
        return access(token, request, principal, conversation_id)

    @router.post("/{token}/more")
    def more(
        token: str, conversation_id: str, after_page: int, request: Request,
        principal=Depends(authenticated),
    ):
        who, chat = authorized(token, request, principal, conversation_id)
        return response(runtime.shop_catalogue.more(who, chat, token, after_page))

    @router.get("/{token}/choices/{number}")
    def inspect(
        token: str,
        number: int,
        conversation_id: str,
        request: Request,
        principal=Depends(authenticated),
    ):
        return access(token, request, principal, conversation_id, number)

    @router.post("/{token}/choices/{number}/test-checkout")
    def create_test_checkout(
        token: str, number: int, conversation_id: str, choice: TestCheckoutChoice,
        request: Request, principal=Depends(authenticated),
    ):
        who, chat = authorized(token, request, principal, conversation_id)
        return response(runtime.shop_catalogue.test_checkout(who, chat, token, number, choice))

    @router.get("/{token}/choices/{number}/test-checkout")
    def read_test_checkout(
        token: str, number: int, conversation_id: str,
        request: Request, principal=Depends(authenticated),
    ):
        who, chat = authorized(token, request, principal, conversation_id)
        return response(runtime.shop_catalogue.test_checkout(who, chat, token, number))

    @router.post("/{token}/choices/{number}/checkout")
    def open_checkout(
        token: str,
        number: int,
        conversation_id: str,
        choice: CheckoutChoice,
        request: Request,
        principal=Depends(authenticated),
    ):
        who, chat = authorized(token, request, principal, conversation_id)
        return response(
            runtime.shop_catalogue.checkout(
                who, chat, token, number, choice.quantity, choice=choice
            )
        )

    @router.get("/{token}/choices/{number}/checkout")
    def read_checkout(
        token: str,
        number: int,
        conversation_id: str,
        quantity: int,
        request: Request,
        principal=Depends(authenticated),
    ):
        who, chat = authorized(token, request, principal, conversation_id)
        return response(runtime.shop_catalogue.checkout(who, chat, token, number, quantity))

    return router
