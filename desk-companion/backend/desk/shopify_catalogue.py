"""Keep buyer-scoped catalogue offers in memory until their short merchant-data expiry."""

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import timedelta
import hashlib
import re
from threading import RLock, Timer
import time
import unicodedata

from .calendar import iso
from .conversation import Conversations
from .shop_guest_checkout import CheckoutChoice, GuestReference, ShopGuestCheckout
from .shopify_catalog_provider import CatalogQuery, GlobalCatalog
from .store import DomainError, encode
from .turn_activity import note_tool

LIFETIME = 9 * 60


def compare_offers(offers, currency, quantity=1):
    """Only compare like currencies. A listed price does not include delivery."""
    offers = [offer for offer in offers if offer.get("available") is True and offer.get("within_budget", True)]
    priced = [offer for offer in offers if offer["currency"] == currency]
    rated = [offer for offer in offers if offer.get("rating")]
    summary = {"priced": len(priced), "rated": len(rated), "count": len(offers)}
    if priced:
        minimum = min(o["amount_minor"] for o in priced)
        summary["lowest_price"] = [o["number"] for o in priced if o["amount_minor"] == minimum]
    for key, metric in (("most_reviewed", "count"), ("highest_rating", "value")):
        if rated:
            maximum = max(o["rating"][metric] for o in rated)
            summary[key] = [o["number"] for o in rated if o["rating"][metric] == maximum]
    # Expose a concrete trade-off instead of converting sparse ratings into a
    # quality score. A seller quoting in a different currency cannot set the gap.
    reviews = [o for o in priced if o.get("rating")]
    if len(reviews) >= 2 and len(summary.get("lowest_price", ())) == 1:
        cheap = next(o for o in priced if o["number"] == summary["lowest_price"][0])
        popular = max(reviews, key=lambda o: o["rating"]["count"])
        if (cheap.get("rating") and cheap is not popular and
                sum(o["rating"]["count"] == popular["rating"]["count"] for o in reviews) == 1):
            summary["tradeoff"] = {
                "cheapest": cheap["number"], "alternative": popular["number"],
                "difference_minor": (popular["amount_minor"] - cheap["amount_minor"]) * quantity,
                "currency": currency, "quantity": quantity,
                "cheapest_count": cheap["rating"]["count"], "alternative_count": popular["rating"]["count"],
            }
    return summary


def first_page(rows, query):
    """Keep relevance but surface the compared offers in the initial three rows.

    Assign positions once, before any offer can be displayed. Later rechecks
    may change a price or badge, never the buyer's option numbers.
    """
    if len(rows) <= 3:
        return rows
    offers = [dict(item["offer"], number=i) for i, item in enumerate(rows, 1)]
    stats = compare_offers(offers, query.currency, query.quantity or 1)
    featured = [1]
    if stats["priced"] > 1 and len(stats["lowest_price"]) == 1:
        featured.extend(stats["lowest_price"])
    if tradeoff := stats.get("tradeoff"):
        featured.append(tradeoff["alternative"])
    if stats["rated"] > 1 and len(stats["most_reviewed"]) == 1:
        featured.extend(stats["most_reviewed"])
    original = list(range(1, len(rows) + 1))
    front = set(list(dict.fromkeys(featured + original))[:3])
    return [rows[i - 1] for i in sorted(original, key=lambda i: i not in front)]


@dataclass
class Search:
    scope: tuple
    query: CatalogQuery
    language: str
    rows: list
    checked: str
    expires: str
    deadline: float
    guests: dict = field(default_factory=dict)
    last_guest: tuple[int, int] | None = None
    checked_offer: dict | None = None
    verified: dict = field(default_factory=dict)


class ShopCatalogue:
    def __init__(self, runtime, *, clock=time.monotonic):
        self.runtime = runtime
        self.clock = clock
        self.api = GlobalCatalog()
        self.guest = ShopGuestCheckout()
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
        return {
            "token": token,
            "query": record.query.model_dump(exclude_none=True),
            "observed_at": record.checked,
            "expires": record.expires,
            **(
                {"guest_draft": {"number": record.last_guest[0], "quantity": record.last_guest[1]}}
                if record.last_guest
                else {}
            ),
            "offers": offers,
            "comparison": compare_offers(offers, record.query.currency, record.query.quantity or 1),
            **({"checked_offer": record.checked_offer} if record.checked_offer else {}),
        }

    def search(self, principal, chat, query, operation, language):
        scope = self._scope(principal, chat)
        token = hashlib.sha256(encode(["public-shop", scope, operation]).encode()).hexdigest()[:32]
        with self.lock:
            if (record := self.rows.get(token)) and record.deadline > self.clock():
                if record.query != query:
                    raise DomainError("OPERATION_ID_CONFLICT", 409)
                return self._snapshot(token, record)
        started = self.clock()
        now = self.runtime.store.clock()
        rows = first_page(self.api.search(query, language), query)
        if self._scope(principal, chat) != scope:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        entry = Search(
            scope,
            query,
            language,
            rows,
            iso(now),
            iso(now + timedelta(seconds=LIFETIME)),
            started + LIFETIME,
        )
        with self.lock:
            self.rows[token] = entry
            if len(self.rows) > 32:
                self.rows.popitem(last=False)
            self._prune()
            return self._snapshot(token, entry)

    def read(self, principal, chat, token):
        scope = self._scope(principal, chat)
        with self.lock:
            row = self.rows.get(token)
            if not row or row.scope != scope or row.deadline <= self.clock():
                return None
            return self._snapshot(token, row)

    def inspect(self, principal, chat, token, number):
        scope = self._scope(principal, chat)
        with self.lock:
            entry = self.rows.get(token)
            if not entry or entry.scope != scope or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if not 1 <= number <= len(entry.rows):
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            selected = entry.rows[number - 1]
            entry.checked_offer = None
        latest = self.api.inspect(selected, entry.query, entry.language)
        if self._scope(principal, chat) != scope:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        with self.lock:
            if self.rows.get(token) is not entry or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if latest is None:
                entry.verified[number] = {**selected["offer"], "available": None}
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
            if latest["checkout"] and entry.query.quantity in (None, 1) and offer["available"] is True and under:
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
                "guest_checkout_available": bool(
                    latest["domain"]
                    and latest["domain"] == selected["domain"]
                    and offer["available"] is True
                    and under
                ),
            }
            entry.checked_offer = checked
            return {**checked, "comparison": self._snapshot(token, entry)["comparison"]}

    def checkout(self, principal, chat, token, number, quantity, *, choice=None):
        scope = self._scope(principal, chat)
        with self.lock:
            entry = self.rows.get(token)
            if not entry or entry.scope != scope or entry.deadline <= self.clock():
                raise DomainError("SHOPIFY_QUOTE_EXPIRED", 410)
            if not 1 <= number <= len(entry.rows) or not 1 <= quantity <= 20:
                raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
            selected = entry.rows[number - 1]
            ref = entry.guests.get((number, quantity))
            if ref and ref.busy:
                raise DomainError("SHOP_CHECKOUT_BUSY", 409)
            if choice is None and (not ref or not ref.checkout_id):
                raise DomainError("SHOP_CHECKOUT_NOT_OPEN", 404)
            if not ref:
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
                latest = self.api.inspect(selected, entry.query, entry.language)
                if (
                    not latest
                    or latest["ids"][1:] != selected["ids"][1:]
                    or not selected["domain"]
                    or latest["domain"] != selected["domain"]
                ):
                    raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
                offer = latest["offer"]
                if (
                    offer["available"] is not True
                    or (choice.unit_minor, choice.currency)
                    != (offer["amount_minor"], offer["currency"])
                    or not entry.query.within_budget(offer, quantity)
                ):
                    raise DomainError("SHOPIFY_OPTION_CHANGED", 409)
                guard()
                with self.lock:
                    entry.last_guest = number, quantity
                ident, data = self.guest.create(latest, quantity, entry.query.country, ref.key)
            guard()
            with self.lock:
                ref.checkout_id = ident
                entry.last_guest = number, quantity
            return {**data, "expires": entry.expires}
        finally:
            with self.lock:
                ref.busy = False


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


def catalogue_reply(view, message):
    return {
        "kind": "real_shop_catalog",
        "mode": "local",
        "saved": False,
        "message": message,
        "catalog_handle": {k: view[k] for k in ("token", "query", "observed_at", "expires")},
    }


def comparison_message(view, zh):
    comparison = view["comparison"]
    currency = view["query"]["currency"]
    parts = []
    if comparison["priced"] >= 2 and len(comparison.get("lowest_price", [])) == 1:
        cheapest = comparison["lowest_price"][0]
        parts.append(
            f"按 {currency} 商品价比较，第 {cheapest} 款最低" if zh else
            f"Option {cheapest} has the lowest listed price in {currency}"
        )
    if comparison["rated"] > 1 and len(comparison["most_reviewed"]) == 1:
        popular = comparison["most_reviewed"][0]
        parts.append(f"第 {popular} 款的评价最多" if zh else f"Option {popular} has the most ratings")
    if not parts:
        return "可比的同币种价格和评价资料有限，请看各款详情。" if zh else "Comparable prices and ratings are limited. Review the individual offers."
    if zh:
        return "，".join(parts) + "。运费和税费要向商家核实。"
    return ". ".join(parts) + ". Shipping and tax need a merchant quote."


def review_option(runtime, principal, chat, token, choice, zh):
    def clarify(message):
        return {"kind": "clarify", "mode": "local", "saved": False, "message": message}

    catalogue = runtime.shop_catalogue
    view = catalogue.read(principal, chat, token)
    if not view:
        return clarify("这组商品报价已过期，请在原卡查询当前售价。" if zh else
                       "These offers expired. Check current prices on the original card.")
    if choice.action == "compare":
        return catalogue_reply(view, comparison_message(view, zh))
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
    else:
        message = f"已核对第 {number} 款的商家、规格和单价，下一步核对结账总价。" if zh else f"Option {number} is verified. Check the seller’s checkout total next."
    return catalogue_reply(view, message)


def present(runtime, principal, chat, key, query, language):
    try:
        view = runtime.shop_catalogue.search(
            principal, chat, CatalogQuery.model_validate(query), key, language
        )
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
        f"Shopify 商品目录返回了 {count} 个可核对的商家选项。"
        if language == "zh"
        else f"Shopify returned {count} merchant options to review."
    )
    if not count:
        message = (
            "本次 Shopify 查询未核实到符合这些条件的在售款式。"
            if language == "zh"
            else "This Shopify search did not verify an available variant that matches."
        )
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

    @router.get("/{token}/choices/{number}")
    def inspect(
        token: str,
        number: int,
        conversation_id: str,
        request: Request,
        principal=Depends(authenticated),
    ):
        return access(token, request, principal, conversation_id, number)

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
