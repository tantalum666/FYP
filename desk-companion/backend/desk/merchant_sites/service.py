"""Quote other merchants. Real checkout remains at the seller. Only registered demos can write."""

from collections import OrderedDict
from datetime import timedelta
from time import monotonic

import httpx

from ..calendar import iso
from ..commerce_review import ChatReviews
from ..store import DomainError
from ..turn_activity import note_tool
from . import retail, routing
from .public import PublicListings
from .presentation import comparison, describe, message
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
        self.providers = {"woo": WooDemo(), "mews": MewsDemo()}
        # Provider deep links, names and the public search itself never enter the model or durable ledger.
        self.links = OrderedDict()

    def _same_scope(self, db, principal, row):
        self.runtime.personal_context.require_owner_transaction(db, principal)
        if not row["epoch"] == stamp(db):
            raise DomainError("SITE_REVIEW_CHANGED", 409)

    def _verify(self, principal, row):
        with self.store.connection() as db:
            self._same_scope(db, principal, row)

    def _view(self, row):
        source = row["source"]
        demo = source in DEMO
        data = row if demo else self.links.get(row["id"])
        display = {k: row[k] for k in ("id", "version", "source", "state", "expires")}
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
        ):
            if k in data:
                display[k] = data[k]
        if source == "mews" and display.get("issue") == "busy":
            display["retry_seconds"] = self.providers[source].retry_in()
        if display["state"] == "offers" and not display.get("unit_only"):
            if summary := comparison(display["offers"], display["kind"] == "stay"):
                display["comparison"] = summary
        return display

    def choose(self, principal, chat, pick, lang):
        from .actions import action, SiteDecision

        zh = lang == "zh"
        ident, number = pick
        view = self.view(principal, chat.id, ident)
        if view["state"] == "expired":
            return routing.clarification(message("expired", view["source"], zh))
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
        if number is not None and not 1 <= number <= len(view.get("offers", [])):
            return routing.clarification(
                "没有这个选项，请按上面的序号选择。"
                if zh
                else "Choose a number from the displayed list."
            )
        if number is not None and view["state"] in {"offers", "review"}:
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
                with self.lock:
                    data = self.links.get(ident)
                    if not data:
                        return routing.clarification(message("expired", view["source"], zh))
                    data["focus"] = number
                    view = self.view(principal, chat.id, ident)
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
            row = self._get(ident, self.owner(principal), chat_id)
            self._verify(principal, row)
            return self._view(row)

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
                AND json_extract(data,'$.source') IN ('woo','mews')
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
            WHERE owner=? AND chat=? AND json_extract(data,'$.source') IN ('woo','mews')
            AND json_extract(data,'$.state') IN ('review','offers')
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

    def _lookup(self, query, source, key, principal, chat, lang, unit_only):
        with self.store.connection() as db:
            self.runtime.personal_context.require_owner_transaction(db, principal)
            epoch = stamp(db)
        before = monotonic()
        issue = None
        offers = []
        binding = None
        try:
            offers, binding = self._offers(source, query, lang)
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
            if source in STAYS:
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
                return self.choose(principal, chat, pick, lang)
            source = routing.target(chat, words, voice_turn)
            if source not in SITES:
                return routing.ask("choose", zh)
            query = SiteQuery.model_validate(raw)
            if source not in DEMO and (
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
            view, issue = self._lookup(query, source, key, principal, chat, lang, unit_only)
            if not view:
                return routing.clarification(message(issue, source, zh))
        return {
            "kind": "site_search",
            "mode": "local",
            "saved": False,
            "site_review": view,
            "message": describe(view, zh),
        }
