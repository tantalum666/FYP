"""Resolve a follow-up against the list Alice actually showed, never a model-supplied ID."""

import re
from typing import Literal

from pydantic import Field, model_validator

from .commerce_review import language_for
from .conversation import preceding_user
from .flight_booking.itinerary_text import command_words
from .flight_booking.market_search import test_mode_continuation
from .flight_booking.shortlist import plain_offer_selection
from .hkd import read_count
from .schemas import StrictModel
from .shopify_catalog_provider import MAX_OFFERS


class AlertStatus(StrictModel):
    """The desktop derives the account and task. Never accept an alert ID."""


STATUS_TOOL = {
    "name": "price_alert_status",
    "description": (
        "Read progress on existing price watches for this task or conversation workspace, "
        "including after a topic change. Use when asked what is being watched, whether "
        "anything reached the target, or why a price reminder has not arrived. "
        "This opens the owner's list. It never creates a new alert, polls a supplier or pays."
    ),
    "parameters": AlertStatus.model_json_schema(),
}


class OfferChoice(StrictModel):
    category: Literal["hotel", "product", "flight"]
    action: Literal[
        "inspect",
        "compare",
        "more",
        "test_checkout",
        "lowest_price",
        "highest_rating",
        "most_reviewed",
        "fastest",
        "reopen",
        "lowest_refundable",
        "price_alert",
    ]
    number: int | None = Field(default=None, ge=1, le=MAX_OFFERS, strict=True)
    product_reference: Literal["recommendation", "selection"] | None = None
    quantity: int | None = Field(default=None, ge=1, le=99, strict=True)
    nonstop_only: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def valid_choice(self):
        if self.action == "price_alert" and self.nonstop_only:
            raise ValueError("Price alerts cover the whole flight search.")
        if self.product_reference or self.quantity is not None:
            if self.category != "product" or self.action not in {"inspect", "test_checkout"}:
                raise ValueError("Use product references and quantities only for a product review.")
            if self.number is not None and self.product_reference:
                raise ValueError("Use one reference to the product.")
        if self.action == "inspect" and self.number is None and not self.product_reference:
            raise ValueError("Supply the displayed position to inspect.")
        if self.number is not None and self.action not in {"inspect", "test_checkout"}:
            raise ValueError("Only inspection and test checkout use a displayed position.")
        if self.category != "product" and (
            self.action in {"highest_rating", "most_reviewed", "more", "test_checkout"} or (self.number or 0) > 10
        ):
            raise ValueError("This option is only available for products.")
        if self.category != "flight" and (self.action == "fastest" or self.nonstop_only):
            raise ValueError("Travel time and stops apply to flights only.")
        if self.nonstop_only and self.action == "inspect":
            raise ValueError("A displayed position already identifies a particular itinerary.")
        if self.action in {"reopen", "lowest_refundable"} and self.category != "hotel":
            raise ValueError("That choice applies to hotels only.")
        return self


TOOL = {
    "name": "review_current_offer",
    "description": (
        "Use for a follow-up to the immediately preceding hotel, flight or Shopify list. "
        "For a specific option use inspect with its displayed one-based number. "
        "For questions about value or the differences between options use compare. "
        "Use more to continue the same Shopify search with the same filters and fetch more products. "
        "For requests to watch prices, notify on a price drop or check again in the background, "
        "use price_alert on a product or flight list or a selected hotel room. It opens a review only. "
        "A product alert covers matching results across shops, excluding delivery and taxes. "
        "Use test_checkout for a Shopify test payment on the current list. "
        "When the buyer specifies an option and test payment in one sentence, pass its number. "
        "For products, use product_reference recommendation to accept the last value pick or "
        "selection for the already checked seller, never guess a number. Include quantity only "
        "for an explicit new count of the same product. This only inspects the variant. "
        "Use lowest_price, fastest, highest_rating or most_reviewed only for an explicit preference. "
        "For flights compare verified total and travel time. Set nonstop_only only for direct flights. "
        "Use reopen when the owner wants to see the current test hotel review or continue its payment. "
        "Use lowest_refundable only for an explicit request for the lowest refundable hotel rate. "
        "A new destination, date or variant needs a fresh search. "
        "This only opens a review. It cannot pay, place an order or confirm a booking."
    ),
    "parameters": OfferChoice.model_json_schema(),
}


def remember(chat, result, *, operation=None, voice_turn=None):
    """Tag only the originating utterance. References stay in the login-scoped chat."""
    if not chat:
        return
    if personal := result.get("personal_plan") or result.get("schedule_options"):
        reference = ("personal", personal["id"])
    elif trip := result.get("trip_plan"):
        reference = ("trip", trip["id"])
    elif blocked := result.get("trip_retry"):
        # A failed calendar recheck allows a read-only comparison retry, not
        # another selection or a silent handoff of the stale itinerary.
        reference = ("trip_retry", blocked)
    elif site := result.get("site_review"):
        reference = ("site", site["id"])
    elif hotel := result.get("hotel_checkout"):
        reference = ("hotel", hotel["id"])
    elif catalogue := result.get("catalog_handle"):
        reference = ("product", catalogue["token"])
    elif (
        (flight := result.get("live_flight_checkout")) and flight.get("id") and flight.get("market")
    ):
        reference = ("flight", flight["id"])
    elif basket := result.get("shopping_order"):
        reference = ("basket", basket["id"])
    else:
        return
    for turn in reversed(chat.items):
        if turn["role"] != "user":
            continue
        if (operation and turn.get("operation_id") == operation) or (
            voice_turn and (turn.get("voice_stream"), turn.get("voice_group")) == voice_turn
        ):
            turn["shown_offer"] = reference
            if reference[0] == "site":
                turn["market_item"] = bool(site.get("market") or site.get("market_test") or site.get("owner_checkout"))
            if reference[0] == "product":
                turn["suggested_number"] = catalogue.get("suggested_number")
            if result.get("trip_parent"):
                turn["trip_parent"] = result["trip_parent"]
            if voice_turn and reference[0] == "flight":
                turn["awaiting_bag_detail"] = not flight["market"].get("checked_bag_kg")
            return


def previous(chat, voice_turn=None):
    return preceding_user(chat, voice_turn).get("shown_offer")


def spoken_offer(chat, voice_turn):
    """The current utterance may request search and comparison in one breath."""
    if voice_turn and voice_turn[1] is not None:
        last = preceding_user(chat)
        if (last.get("voice_stream"), last.get("voice_group")) == voice_turn:
            return last.get("shown_offer")
    return None


def quantity_change(runtime, principal, chat, words, voice_turn=None):
    """A quantity alone can refine only the just-shown, unexpired catalogue."""
    match = re.fullmatch(
        r"(?:(?:我?要|改[为為成]|[买買]|一共|就)\s*)?(\S{1,4}?)\s*(?:件|本)(?:吧|就好)?"
        r"|(?:make (?:it|that) )?([1-9][0-9]?)\s*(?:pieces?|items?|units?|copies)",
        command_words(words), re.I,
    )
    if not match:
        return None
    reference = previous(chat, voice_turn)
    count = read_count(match[1] or match[2])
    if not reference or reference[0] != "product" or not count or count > 99:
        return None
    view = runtime.shop_catalogue.read(principal, chat, reference[1])
    if view and view.get("checked_offer"):
        return OfferChoice(category="product", action="inspect", product_reference="selection", quantity=count)
    if view and not view.get("guest_draft"):
        return {**view["query"], "quantity": count}
    return None


def test_item(words):
    """Extract an explicit position, never infer it from a count or payment alone."""
    text = command_words(words).casefold()
    if not re.search(r"(?:[测測][试試]|模[拟擬])(?:卡|付款|支付|结账|結帳)|\btest (?:card|payment|checkout)\b", text):
        return None
    if re.search(r"不|[别別换換改]|唔|取消|[还還]是|[对對]比|[颜顏]色|[尺码碼]|机票|酒店|\b(?:don't|instead|not|or|change|cancel|size)\b", text):
        return None
    count = r"[一二三四五六七八九十两兩百零〇0-9]{1,6}"
    positions = re.findall(rf"第\s*({count})\s*(?:款|件|项|項|个|個)?|\b(?:option|item|number)\s*#?(\d+)\b", text)
    if len(positions) != 1:
        return None
    number = read_count("".join(positions[0]))
    if not number or number > MAX_OFFERS:
        return None
    rest = re.sub(rf"第\s*{count}\s*(?:款|件|项|項|个|個)?", "", text)
    counts = re.findall(rf"({count})\s*(?:件|本|个|個|pieces?\b|units?\b|copies\b)", rest)
    return number, {read_count(n) for n in counts}


def direct_choice(chat, words, voice_turn=None):
    """Handle plain selectors locally. Leave qualified requests to the existing model."""
    from .price_watches import requested_target
    reference = previous(chat, voice_turn)
    watch_kind = {"product": "shop", "flight": "air", "hotel": "hotel"}
    if reference and reference[0] in watch_kind and (target := requested_target(words)):
        if not target.get("kind") or target["kind"] == watch_kind[reference[0]]:
            return OfferChoice(category=reference[0], action="price_alert")
    if not reference or reference[0] not in {"hotel", "product"}:
        return None
    category = reference[0]
    text = command_words(words).casefold()
    if category == "hotel" and test_mode_continuation(text):
        return OfferChoice(category="hotel", action="reopen")
    if category == "product":
        if suggestion := re.fullmatch(
            r"(?:那就|就|[选選买買]|我要)?(?:按|听|聽)?你推[荐薦]的(?:那?[款个個件])?"
            r"(?:[,、 ]*(?:要|[买買]|改成)?([一二两兩三四五六七八九十0-9]{1,2})\s*[本件个個])?"
            r"(?:[,、 ]*(?:用|走)?([测測][试試](?:卡|付款|支付)|模[拟擬]付款))?吧?", text
        ):
            count = read_count(suggestion[1]) if suggestion[1] else None
            if not suggestion[1] or count and count <= 99:
                return OfferChoice(category="product", product_reference="recommendation",
                                   action="test_checkout" if suggestion[2] else "inspect", quantity=count)
        if picked := test_item(text):
            return OfferChoice(category=category, action="test_checkout", number=picked[0])
        if re.fullmatch(
            r"(?:[帮幫]我|我想|那就|就|请|請)?(?:用|走)?(?:shopify\s*)?(?:[测測][试試]|模[拟擬])"
            r"(?:卡|付款|支付|结账|結帳)(?:[买買](?:这|這)[个個件款]?)?(?:吧)?"
            r"|(?:use |try )?(?:a )?test (?:card|payment|checkout)", text,
        ):
            return OfferChoice(category=category, action="test_checkout")
        if re.fullmatch(
            r"(?:(?:再|继续|繼續)?[查找搜看翻]看?|换|換)?(?:下一[批页頁]|更多|几款|幾款)(?:商品|款式)?(?:吧)?"
            r"|(?:show (?:me )?|load )?(?:more(?: products| options)?|next page)", text,
        ):
            return OfferChoice(category=category, action="more")
        ordinal = re.fullmatch(
            r"(?:[请請]|[帮幫]我|那就|就|[买買选選]|看看|要|核对|核對)*第\s*(\S{1,6}?)\s*(?:款|件|项|項|个|個)?(?:吧)?",
            text,
        )
        if ordinal and (position := read_count(ordinal[1])) and position <= MAX_OFFERS:
            return OfferChoice(category=category, action="inspect", number=position)
    text = re.sub(r"(?<=第)[四五六七八九十]", lambda m: str(4 + "四五六七八九十".index(m[0])), text)
    if re.search(r"班|趟|flight|航班|机票|機票", text):
        return None
    # “两件” changes quantity. Only an ordinal like “第二件” picks a row.
    if "第" in text:
        unit = (
            r"[家间間]|[家个個]酒店|[个個]房型|种房型"
            if category == "hotel"
            else r"[件款](?:商品)?"
        )
        text = re.sub(rf"(?:{unit})(?=吧?$)", "个", text)
    elif re.search(r"[0-9一二三四五六七八九十两兩]\s*[件款间間个個家]", text) and "最" not in text:
        return None
    elif category == "hotel":
        text = re.sub(r"\bhotel$", "one", text)
    else:
        text = re.sub(r"\b(?:product|item)$", "one", text)
    text = re.sub(r"^(?:那就|那|就)(?=[选選买買订訂要])", "", text)
    number = plain_offer_selection(text)
    if isinstance(number, int) and 1 <= number <= 10:
        return OfferChoice(category=category, action="inspect", number=number)
    if action := price_action(text):
        return OfferChoice(category=category, action=action)
    return None


def price_action(text):
    """Distinguish a comparison from a request to inspect the cheapest offer."""
    if re.fullmatch(
        r"(?:(?:请|請|[帮幫]我|我想|就|那)[ ,，]*)*(?:[选選挑订訂买買]|要)?最(?:便宜|平|低[价價])的?(?:那?[一1]?[个個家款件])?吧?|"
        r"(?:(?:pick|choose|select|book) )?(?:the )?cheapest(?: one)?",
        text,
    ):
        return "lowest_price"
    if re.fullmatch(
        r"哪[个個款家]最(?:划算|便宜|值)|哪[个個家款]性[价價]比最[好高]|比[较較]一下|"
        r"(?:compare (?:them|these)|which (?:one )?is (?:better|cheapest|best value))",
        text,
    ):
        return "compare"
    return None


def review(runtime, principal, chat, choice, language, *, voice_turn=None, words=""):
    from . import hotel_rates, shopify_catalogue

    reference = spoken_offer(chat, voice_turn) or previous(chat, voice_turn)
    zh = language == "zh"
    if reference and reference[0]=="site" and not chat.attachment_ids:
        from .merchant_sites import routing
        from .merchant_sites.market_review import Edit

        # The model may interpret a position on the last trusted list only.
        # No checkout, test switch, payment, review token or amount is accepted.
        if routing.can_inspect(chat,words,voice_turn) and choice.category=="product":
            pick = None
            if choice.action=="inspect" and choice.number:
                units=routing.requested_units(words)
                if units is None or 1<=units<=20:
                    pick=Edit(choice.number,units)
            elif choice.action in {"compare","lowest_price"}:
                pick=choice.action
            if pick is not None:
                return runtime.site_offers.choose(principal,chat,(reference[1],pick),language)
        return routing.clarification("请按当前商品列表核对序号，未提交订单。" if zh
            else "Please check the current item number. No order submitted.")
    if not reference or choice.category != reference[0] or chat.attachment_ids:
        return hotel_rates.reply(
            "请说明要核对哪一组报价。" if zh else "Which list of offers should I check?",
            clarify=True,
        )
    runtime.personal_context.require_visible(principal)
    if choice.action == "price_alert":
        from .price_watches import contextual_draft
        return contextual_draft(runtime, principal, chat, reference, words, zh)
    if choice.category == "flight":
        from .flight_booking import live_chat, preferences

        service = runtime.live_flight_checkouts
        view = service.view(principal, chat.id, reference[1])
        if choice.action == "inspect":
            result = live_chat.select_choice(
                service, principal, chat, view, choice.number, "", language
            )
            if result:
                return result
        elif view["state"] in {"searching", "offers", "review", "seller_only"}:
            metric = {"compare": "both", "lowest_price": "price", "fastest": "duration"}[
                choice.action
            ]
            result = service.action(
                principal,
                chat.id,
                view["id"],
                "fare_" + metric,
                view["version"],
                preference_pick=choice.action != "compare",
                nonstop_only=choice.nonstop_only,
            )
            return preferences.comparison_reply(result, chat, zh)
        return live_chat.reply(view, chat, "", language)
    if choice.category == "hotel":
        return hotel_rates.review_option(runtime, principal, chat, reference[1], choice, zh)
    picked = test_item(words or "") if choice.action in {"test_checkout", "inspect"} else None
    token = reference[1]
    if picked or choice.product_reference or choice.quantity:
        origin = preceding_user(chat, voice_turn if not spoken_offer(chat, voice_turn) else None)
        number, quantities = picked or (choice.number, set())
        if choice.quantity:
            quantities.add(choice.quantity)
        return shopify_catalogue.review_selection(
            runtime, principal, chat, token, choice, zh, number=number, quantities=quantities,
            suggestion=origin.get("suggested_number"), test=bool(picked) or choice.action == "test_checkout",
        )
    return shopify_catalogue.review_option(runtime, principal, chat, token, choice, zh)


def turn(runtime, payload, principal, chat):
    if (
        not chat
        or not principal
        or principal.get("kind") != "owner"
        or payload.shopping_review
        or payload.flight_review
        or payload.selected_commerce_card
        or payload.attachment_ids
        or chat.attachment_ids
    ):
        return None
    if choice := direct_choice(chat, payload.message):
        return review(
            runtime, principal, chat, choice, language_for(payload.message, payload.language),
            words=payload.message,
        )
    if query := quantity_change(runtime, principal, chat, payload.message):
        if isinstance(query, OfferChoice):
            return review(runtime, principal, chat, query, language_for(payload.message, payload.language),
                          words=payload.message)
        return {"shopify_query": query, "saved": False}
    return None
