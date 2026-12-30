"""Quote other merchants. Real checkout remains at the seller. Only registered demos can write."""

from collections import OrderedDict
from datetime import timedelta
from time import monotonic

import httpx

from ..calendar import iso
from ..commerce_review import ChatReviews
from ..store import DomainError
from ..turn_activity import note_tool
from . import retail, routing, market_review, owner_checkout
from .guest_checkout import GuestCheckout
from .stripe_test import CardTest
from .marketplace import MARKETPLACES, TEST_STORE, Listing, search_url, market_for
from .market_search import MarketplaceSearch
from .zinc_test import ZincTest
from .public import PublicListings
from .presentation import comparison, describe, marketplace_comparison, message
from .request import DEMO, SITES, STAYS, SiteQuery
from .woo_demo import WooDemo
from .mews_demo import MewsDemo

FAILURES = (
    httpx.HTTPError,
    KeyError,
    IndexError,
    AttributeError,
    TypeError,
    ValueError,
    TimeoutError,
    OSError,
)
AUTH = {
    "PRIVATE_CONTEXT_HIDDEN",
    "OWNER_SIGN_IN_REQUIRED",
    "AUTH_REQUIRED",
    "CONVERSATION_SCOPE_CHANGED",
}


def stamp(db):
    return db.execute("SELECT epoch FROM personal_settings WHERE id=1").fetchone()[0]


def validate(query, source, now):
    if source in STAYS:
        if (
            query.product
            or not (query.checkin and query.checkout)
            or (source != "mews" and not query.city)
        ):
            return "details"
        if (
            query.checkin < now.date()
            or not 0 < (query.checkout - query.checkin).days <= 30
            or query.rooms > query.adults
        ):
            return "dates"
        if query.children or (source == "mews" and (query.adults > 2 or query.rooms != 1)):
            return "guests"
        if source == "mews" and (query.city or query.hotel):
            return "demo_property"
    elif not query.product:
        return "details"
    return ""


class SiteOffers(ChatReviews):
    def __init__(self, runtime):
        super().__init__(runtime, "SITE")
        self.public = PublicListings()
        self.providers = {"woo": WooDemo(), "mews": MewsDemo(), TEST_STORE: ZincTest()}
        self.market_search = MarketplaceSearch(runtime)
        self.guest = GuestCheckout(self)
        self.card_test = CardTest(self)
        # Provider deep links, names and the public search itself never enter the model or durable ledger.
        self.links = OrderedDict()

    def _same_scope(self, db, principal, row):
        self.runtime.personal_context.require_owner_transaction(db, principal)
        if not row["epoch"] == stamp(db):
            raise DomainError("SITE_REVIEW_CHANGED", 409)

    def _verify(self, principal, row):
        with self.store.connection() as db:
            self._same_scope(db, principal, row)

    def _view(self, row, owner=None):
        source = row["source"]
        if source == owner_checkout.SOURCE:
            return owner_checkout.card(self, row, owner)
        demo = source in DEMO
        data = row if demo else self.links.get(row["id"])
        display = {k: row[k] for k in ("id", "version", "source", "state", "expires")}
        if source == TEST_STORE:
            return market_review.display(self, row, display)
        display.update(
            demo=demo, label=SITES[source][0], kind="stay" if source in STAYS else "product"
        )
        if row["state"] == "superseded":
            return dict(display, state="expired", issue="replaced")
        if not data or (
            row["state"] in {"offers", "review", "handoff"}
            and row["expires"] <= iso(self.store.clock())
        ):
            return dict(display, state="expired")
        for k in (
            "query",
            "offers",
            "issue",
            "search_url",
            "selected",
            "changed",
            "receipt",
            "focus",
            "unit_only",
            "market",
            "test_requested",
        ):
            if k in data:
                display[k] = data[k]
        if source == "mews" and display.get("issue") == "busy":
            display["retry_seconds"] = self.providers[source].retry_in()
        if source in MARKETPLACES:
            if display.get("offers") and display["offers"][0].get("basis") == "sandbox":
                return dict(display, native_test=True, can_rehearse=False, test_requested=False)
            display["can_rehearse"] = self.providers[TEST_STORE].available()
            if not display["can_rehearse"] and self.card_test.path:
                from .trial_checkout import offer as card_offer

                display["offers"] = [
                    dict(item, card_only=bool(card_offer(self, {"state": "review"}, item)))
                    for item in display.get("offers", [])
                ]
                display["can_rehearse"] = any(item["card_only"] for item in display["offers"])
            if summary := marketplace_comparison(
                display.get("offers", []), display.get("unit_only")
            ):
                display["comparison"] = summary
            return display
        if (
            display["state"] == "offers"
            and not display.get("unit_only")
            and all(x.get("total_minor") is not None for x in display["offers"])
        ):
            if summary := comparison(display["offers"], display["kind"] == "stay"):
                display["comparison"] = summary
        return display

    def _focus(self, principal, chat, view, number, *, test=False):
        """Invalidate controls rendered before a spoken selection or mode change."""
        ident = view["id"]
        with self.lock:
            data = self.links.get(ident)
            if data:
                row = self._get(ident, self.owner(principal), chat.id)
                market_review.check(row["state"] == "offers" and row["version"] == view["version"])
                if row["source"] in MARKETPLACES and (
                    data.get("focus") != number or test != data.get("test_requested")
                ):
                    row["version"] += 1
                    with self.store.connection(write=True) as db:
                        self._same_scope(db, principal, row)
                        self._write_row(db, row)
                    data["test_requested"] = test
                data["focus"] = number
            return self.view(principal, chat.id, ident)

    def _ask_for_choice(self, principal, chat, ident, number, zh):
        view = self.view(principal, chat.id, ident)
        return self._result(self._focus(principal, chat, view, number, test=True), zh)

    def choose(self, principal, chat, pick, lang, *, test=False):
        from .actions import action, SiteDecision

        zh = lang == "zh"
        ident, number = pick
        view = self.view(principal, chat.id, ident)
        if view["state"] == "expired":
            return routing.clarification(message("expired", view["source"], zh))
        edit = number if isinstance(number, market_review.Edit) else None
        if edit:
            number = edit.number
        if record := view.get("owner_checkout"):
            if record["status"] != "chosen" and (test or edit or type(number) is int):
                return routing.clarification(
                    "这笔购物已经进入原站或留有结果，不能替换原单。请先核对购买记录。"
                    if zh
                    else "This checkout already has a handoff or result. Check the original purchase first."
                )
            if (
                record["editable"]
                and record["status"] == "chosen"
                and (test or edit or type(number) is int)
            ):
                view = owner_checkout.amend(
                    self, principal, chat, view, edit or market_review.Edit(number, None), test=test
                )
                if view is None:
                    return routing.clarification(
                        "原列表已过期或没有这项选择。旧确认已关闭，请重新查找。"
                        if zh
                        else "That selection isn't available. The previous checkout is closed. Please search again."
                    )
            return self._result(view, zh)
        if view.get("market_test"):
            if edit and edit.by_owner:
                return routing.clarification(
                    "当前是模拟下单。请先取消模拟订单，再按商城重新选款。"
                    if zh
                    else "This is a simulation. Close it, then select a fresh store listing."
                )
            if view["state"] == "review" and (edit or type(number) is int):
                view = market_review.amend(
                    self, principal, chat, view, edit or market_review.Edit(number, None)
                )
                if view.get("issue") == "insufficient":
                    return routing.clarification(message("insufficient", "retail", zh))
            return self._result(view, zh)
        market = view["source"] in MARKETPLACES
        if view.get("native_test"):
            return self._result(view, zh)
        if market and edit and edit.units and view["state"] == "offers":
            view = market_review.amend(self, principal, chat, view, edit)
            if number is None and view.get("test_requested"):
                number = view.get("focus")
            if view["state"] == "expired" or (number is None and not test and not edit.by_owner):
                return self._result(view, zh)
        if market and edit and edit.by_owner:
            if test or view.get("test_requested"):
                return routing.clarification(
                    "测试候选不可直接转成真实购买，请重新查询原商城。"
                    if zh
                    else "Start a fresh store search before leaving a rehearsal."
                )
            number = (
                number or view.get("focus") or (1 if len(view.get("offers", [])) == 1 else None)
            )
            if number and not view.get("unit_only") and 1 <= number <= len(view.get("offers", [])):
                offer = view["offers"][number - 1]
                if offer.get("open_record"):
                    return {
                        "kind": "purchase_history",
                        "mode": "local",
                        "purchase_filter": "shop",
                        "purchase_record": offer["open_record"],
                        "saved": False,
                        "message": "请先核对这笔现有记录。"
                        if zh
                        else "Check this existing purchase first.",
                    }
                result = action(
                    self,
                    principal,
                    ident,
                    SiteDecision(
                        action="handoff",
                        conversation_id=chat.id,
                        version=view["version"],
                        number=number,
                        item=Listing.from_offer(offer).identity,
                        units=view["query"]["quantity"],
                    ),
                )
                return self._result(result, zh)
        if market and test and number is None:
            number = view.get("focus") or (1 if len(view.get("offers", [])) == 1 else None)
            if number is None:
                if view["state"] == "offers":
                    return self._ask_for_choice(principal, chat, ident, None, zh)
                return routing.clarification(
                    "请选择要演练的编号或发送该站的商品链接。"
                    if zh
                    else "Which option or product link should I use for the simulation?"
                )
        if view.get("unit_only") and view["demo"]:
            return routing.clarification(
                "请先告诉我数量，再选款核价。"
                if zh
                else "How many would you like before I check the item?"
            )
        if number in ("compare", "lowest_price"):
            number = (
                (view.get("comparison") or {}).get("lowest") if number == "lowest_price" else None
            )
            if market and not number and view.get("comparison"):
                reply = self._result(view, zh)
                reply["message"] = view["comparison"]["zh" if zh else "en"] + (
                    "未计运税和卖家评价。"
                    if zh
                    else " Shipping, taxes and seller ratings aren't included."
                )
                return reply
        if number is not None and not 1 <= number <= len(view.get("offers", [])):
            return routing.clarification(
                "没有这个选项，请按上面的序号选择。"
                if zh
                else "Choose a number from the displayed list."
            )
        if number is not None and view["state"] in {"offers", "review"}:
            if market and (test or view.get("test_requested")):
                if view.get("unit_only"):
                    return self._ask_for_choice(principal, chat, ident, number, zh)
                if (
                    not view.get("can_rehearse")
                    or view["offers"][number - 1].get("card_only") is False
                ):
                    return routing.clarification(message("disabled", view["source"], zh))
                offer = view["offers"][number - 1]
                if view["query"]["quantity"] > (offer.get("listed_units") or 20):
                    return routing.clarification(message("insufficient", "retail", zh))
                result = action(
                    self,
                    principal,
                    ident,
                    SiteDecision(
                        action="test",
                        conversation_id=chat.id,
                        version=view["version"],
                        number=number,
                        item=Listing.from_offer(offer).identity,
                        units=view["query"]["quantity"],
                    ),
                )
                return self._result(result, zh)
            if view["demo"]:
                try:
                    view = action(
                        self,
                        principal,
                        ident,
                        SiteDecision(
                            action="review",
                            conversation_id=chat.id,
                            number=number,
                            version=view["version"],
                        ),
                    )
                except DomainError as exc:
                    if exc.code in AUTH:
                        raise
                    return routing.clarification(
                        message("busy" if exc.code == "SITE_BUSY" else "error", view["source"], zh)
                    )
                except FAILURES:
                    return routing.clarification(message("error", view["source"], zh))
            else:
                view = self._focus(principal, chat, view, number)
        if market:
            return self._result(view, zh)
        if view.get("issue") == "busy":
            msg = message("busy", view["source"], zh)
        elif view["state"] == "review":
            msg = (
                "已核价，请在卡片核对后确认。尚未提交。"
                if zh
                else "Check the new price and confirm on the card. Nothing submitted."
            )
        elif not view["demo"] and number is not None:
            msg = (
                "请在原网站核对最后价格并完成操作，尚未下单。"
                if zh
                else "Complete checkout on the seller site. No order has been placed."
            )
        else:
            msg = describe(view, zh)
        return {
            "kind": "site_search",
            "mode": "local",
            "saved": False,
            "site_review": view,
            "message": msg,
        }

    def view(self, principal, chat_id, ident):
        with self.lock:
            owner = self.owner(principal)
            row = self._get(ident, owner, chat_id)
            self._verify(principal, row)
            return owner_checkout.attach_pending(self, principal, row, self._view(row, owner))

    def pending_id(self, principal, chat_id, task_id):
        """A live demo review can restore its local dismissal after a restart.

        Never reconstruct a transcript, an ordinal or a permission from it.
        """
        if not chat_id or not self.runtime.personal_context.visible(principal):
            return None
        owner = self.owner(principal)
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            rows = db.execute(
                """SELECT id FROM site_offer_reviews
                WHERE owner=? AND chat=? AND json_extract(data,'$.task_id') IS ?
                AND json_extract(data,'$.epoch')=?
                AND json_extract(data,'$.expires')>?
                AND json_extract(data,'$.source') IN ('woo','mews','market_test')
                AND json_extract(data,'$.state') IN ('offers','review')
                AND json_extract(data,'$.reference') IS NULL LIMIT 2""",
                (owner, chat_id, task_id, stamp(db), iso(self.store.clock())),
            ).fetchall()
        return rows[0][0] if len(rows) == 1 else None

    def supersede(self, principal, chat, *, ident=None, dismiss=False):
        if chat.owner != self.owner(principal):
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        with self.store.connection(write=True) as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            return self._retire_offers(db, chat, ident=ident, dismiss=dismiss)

    @staticmethod
    def _retire_offers(db, chat, except_id="", *, ident=None, dismiss=False):
        return db.execute(
            """UPDATE site_offer_reviews
            SET data=json_set(data,'$.state',?,'$.version',json_extract(data,'$.version')+1),
                serial=serial+1
            WHERE owner=? AND chat=? AND json_extract(data,'$.source') IN ('woo','mews','market_test','amazon','ebay','shopee')
            AND json_extract(data,'$.state') IN ('review','offers','handoff')
            AND id<>? AND (? IS NULL OR id=?)""",
            ("declined" if dismiss else "superseded", chat.owner, chat.id, except_id, ident, ident),
        ).rowcount

    def _offers(self, source, query, lang):
        if source in DEMO:
            adapter = self.providers.get(source)
            if not adapter:
                raise DomainError("SITE_DEMO_DISABLED", 409)
            binding = adapter.binding()
            try:
                return adapter.offers(query, binding), binding
            except DomainError as error:
                if source != "mews" or error.code != "SITE_BUSY":
                    raise
                # Retain the exact conditions and provider for a read-only retry.
                return None, binding
        if source in STAYS:
            from . import stays

            return stays.offers(self.public, source, query, lang), None
        return retail.offers(self.public, source, query), None

    def _spoken_item(self, principal, chat, query, source, words, voice_turn):
        if not voice_turn or source not in {"taobao", "tmall", "jd", "hktvmall"}:
            return query
        last = next(routing.previous(chat, voice_turn), {})
        if routing.only_color_changed(words) and query.color:
            ref = last.get("shown_offer")
            if ref and ref[0] == "site":
                prior = self.view(principal, chat.id, ref[1])
                if prior["source"] == source and prior["state"] in {"handoff", "offers"}:
                    accepted = prior["query"]
                    return query.model_copy(
                        update={"product": accepted["product"], "size": accepted.get("size")}
                    )
        return retail.restated_item(query, words) if last.get("site_unclear") else query

    def _lookup(
        self,
        query,
        source,
        key,
        principal,
        chat,
        lang,
        unit_only,
        *,
        market=None,
        direct=None,
        test=False,
    ):
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            epoch = stamp(db)
        before = monotonic()
        issue = None
        offers = []
        binding = None
        try:
            if direct:
                offers = [direct.reference()]
            elif source in MARKETPLACES and self.market_search.enabled:

                def guard():
                    self._verify(principal, {"epoch": epoch})
                    if self.runtime.voice.conversations.entries.get(chat.id) is not chat:
                        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)

                offers = self.market_search.search(
                    source, market, query, chat.owner + "/" + key, guard
                )
            else:
                offers, binding = self._offers(source, query, lang)
                if source in MARKETPLACES:
                    offers = retail.named_market(offers, source, market)
            if offers is None:
                issue, offers = "busy", []
        except DomainError as exc:
            if exc.code in AUTH:
                raise
            issue = {"SITE_BUSY": "busy", "SITE_DEMO_DISABLED": "disabled"}.get(exc.code, "error")
        except FAILURES:
            issue = "error"
        note_tool(
            "merchant_search",
            issue or ("ok" if offers else "no_match"),
            duration_ms=round(1000 * (monotonic() - before)),
        )
        data = {
            "query": query.model_dump(mode="json", exclude_none=True),
            "offers": offers,
            "unit_only": unit_only,
        }
        if source not in DEMO:
            if source in MARKETPLACES:
                url = search_url(source, market, query) if not direct else None
                data.update(market=market, test_requested=test)
            elif source in STAYS:
                from . import stays

                url = stays.link(source, query)
            else:
                url = retail.link(source, query)
            if url:
                data["search_url"] = url
        self.owner(principal)
        retryable = source == "mews" and issue == "busy" and binding
        if not offers and not data.get("search_url") and not retryable:
            return None, issue or "no_result"
        if not offers:
            data["issue"] = "busy" if retryable else "handoff"
        record = dict(
            source=source, epoch=epoch, expires=iso(self.store.clock() + timedelta(minutes=12))
        )
        if source in DEMO:
            record.update(data, binding=binding)

        def validate_source(db):
            self._same_scope(db, principal, record)
            # A replacement must invalidate the previous unsubmitted demo
            # approval, including a confirmation racing from another tab.
            self._retire_offers(db, chat, record["id"])

        with self.lock:
            row = self.insert(
                record,
                "site/" + key,
                principal,
                chat,
                state="offers" if offers or retryable else "handoff",
                validate_source=validate_source,
            )
            if source not in DEMO:
                self.links.setdefault(row["id"], data)
                while len(self.links) > 96:
                    self.links.popitem(last=False)
            return self._view(row), None

    @staticmethod
    def _result(view, zh):
        return {
            "kind": "site_search",
            "mode": "local",
            "saved": False,
            "site_review": view,
            "message": describe(view, zh),
        }

    def by_link(self, principal, chat, key, item, words, lang):
        units = routing.requested_units(words)
        if units is not None and not 1 <= units <= 20:
            return routing.clarification(
                "请确认单一数量，最多 20 件。"
                if lang == "zh"
                else "Specify a single quantity up to 20."
            )
        query = SiteQuery(product=SITES[item.site][0], quantity=units or 1)
        view, _ = self._lookup(
            query,
            item.site,
            key,
            principal,
            chat,
            lang,
            units is None,
            market=item.market,
            direct=item,
            test=routing.test_mode(words),
        )
        return self._result(view, lang == "zh")

    def reply(
        self,
        principal,
        chat,
        key,
        raw,
        words,
        lang,
        *,
        cached=False,
        reference=None,
        scope=None,
        voice_turn=None,
    ):
        zh = lang == "zh"
        owner = self.owner(principal)
        if cached:
            if not reference or not scope or scope["login"] != owner:
                return routing.clarification(message("expired", "retail", zh))
            view = self.view(principal, scope["chat"], reference)
        else:
            if not chat or chat.owner != owner:
                raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
            if pick := routing.selection(chat, words, voice_turn):
                return self.choose(principal, chat, pick, lang, test=routing.test_mode(words))
            source = routing.target(chat, words, voice_turn)
            if source not in SITES:
                return routing.ask("choose", zh)
            if source == "ebay" and routing.native_ebay(words):
                return routing.request_sandbox_link(zh)
            query = SiteQuery.model_validate(raw)
            if source not in DEMO | MARKETPLACES and (
                query.test_only or routing.rehearsal(words, chat, voice_turn)
            ):
                return routing.clarification(message("test", source, zh))
            if source in DEMO and not routing.rehearsal(words, chat, voice_turn):
                return routing.clarification(
                    (
                        "这里只能连接测试环境。要走一遍测试吗？"
                        if zh
                        else "Only the demo environment is connected. Use it for a test?"
                    )
                )
            issue = validate(query, source, self.store.clock())
            if issue:
                return routing.clarification(message(issue, source, zh))
            unit_only = False
            if source not in STAYS:
                query = self._spoken_item(principal, chat, query, source, words, voice_turn)
                count = routing.units_in_request(chat, words, source, voice_turn)
                if count is not None and not 1 <= count <= 20:
                    return routing.clarification(
                        "请告诉我这一款要买几件，最多 20 件。"
                        if zh
                        else "Please give one quantity from 1 to 20 for this item."
                    )
                unit_only = count is None
                query = query.model_copy(update={"quantity": count or 1})
            market = None
            if source in MARKETPLACES:
                named = next(
                    (
                        line["text"]
                        for line in routing.previous(chat, voice_turn)
                        if routing.explicit_site(line.get("text", "")) == source
                    ),
                    words,
                )
                market = market_for(source, words if routing.explicit_site(words) else named)
                if not market:
                    return routing.clarification(
                        "这个地区暂时无法核对，请发该站商品页链接。"
                        if zh
                        else "Please send a supported regional product link."
                    )
            view, issue = self._lookup(
                query,
                source,
                key,
                principal,
                chat,
                lang,
                unit_only,
                market=market,
                test=source in MARKETPLACES and routing.rehearsal(words, chat, voice_turn),
            )
            if not view:
                return routing.clarification(message(issue, source, zh))
        return self._result(view, zh)
