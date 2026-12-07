"""Show spoken purchase requests in the same owner review used by typed chat."""

from . import hkd, hotel_rates, shopify_catalogue
from .flight_booking import live_chat, market_search
from .shop_checkout import conversation as shopping
from .shop_checkout.cart_changes import BasketChange
from .store import DomainError

def quote_tools(runtime, principal):
    if (not principal or principal.get("kind") != "owner" or not principal.get("session")
            or not runtime.personal_context.visible(principal)):
        return frozenset()
    names = {"hotel_rate_search"}
    if runtime.shop_orders.enabled:
        names.update(("sandbox_shop_search", "sandbox_shop_quote", "sandbox_shop_revise"))
    flights = runtime.live_flight_checkouts
    if flights.test_purchase_available or (
        not flights.classroom and (
            not runtime.letsfg_enabled or runtime.letsfg_auth.account().get("connected")
        )
    ):
        names.add("live_flight_search")
    return frozenset(names)


def available(runtime, principal):
    return bool(quote_tools(runtime, principal))


def flight_follow_up(runtime, principal, chat, key, words, lang):
    if (
        "live_flight_search" not in quote_tools(runtime, principal)
        or not chat
        or chat.attachment_ids
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        return None
    continuation = live_chat.market_follow_up(runtime, principal, chat, words, lang, allow_current=True)
    if not continuation:
        return None
    if continuation.get("market_flight_request"):
        continuation, _ = prepare(runtime, principal, chat, key, continuation, words, lang)
    return continuation["live_flight_checkout"], continuation["message"]


def prepare(runtime, principal, chat, call_key, result, words, lang):
    if "hotel_rate_query" in result:
        tool = "hotel_rate_search"
    else:
        tool = ("sandbox_shop_quote" if "shop_quote" in result else
                "sandbox_shop_revise" if "shop_revision_request" in result else "live_flight_search")
    if (
        tool not in quote_tools(runtime, principal)
        or not chat
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    if tool == "hotel_rate_search":
        from .assistant import AssistantMessage

        payload = AssistantMessage(message=words.strip()[:3000] or "Hotel rates",
                                   language=lang, task_id=chat.task_id)
        hotel = hotel_rates.present(runtime, principal, payload, result["hotel_rate_query"],
                                    chat=chat, key=call_key)
        sentence = spoken = hotel["message"]
        row = {"state": hotel["kind"]}
        event = {"type": "hotel_checkout"}
        if hotel.get("hotel_checkout"):
            event["hotel_checkout"] = hotel["hotel_checkout"]
    elif "shop_quote" in result or "shop_revision_request" in result:
        if shopify_catalogue.seller_intent(words) is not None:
            raise DomainError("SHOP_DIFFERENT_SELLER", 409)
        if "shop_quote" in result:
            row = runtime.shop_orders.attach(result["shop_quote"], call_key, principal, chat)
        else:
            row = runtime.shop_orders.revise(BasketChange.model_validate(result["shop_revision_request"]),
                                             call_key, principal, chat, words)
        sentence = shopping.describe(row, lang)
        options = row.get("alternatives") or []
        total = row.get("review_minor")
        if total is None and len(options) == 1:
            total = options[0].get("total_minor")
        price = hkd.amount(total)
        if row["state"] in {"edit_unavailable","revising","cancelled"}:
            spoken = sentence
        elif price:
            spoken = (f"测试商店含运费是{price['spoken_zh']}，购物清单已经放进对话。" if lang == "zh" else
                      f"The test shop basket is {price['display']} with delivery. Check the items in the chat.")
        else:
            spoken = "测试商店的可选商品和含运费价格已经放进对话。" if lang == "zh" else "The chat shows the matching test shop products with delivery."
        event = {"type": "shopping_checkout", "shopping_order": row}
    else:
        flights = runtime.live_flight_checkouts
        provider, agency = market_search.checkout_seller(
            words, chat, test_only=flights.classroom, enrolled=flights.test_purchase_available,
            live_provider=flights.live_supplier,
        )
        query = market_search.accepted_airports(result["market_flight_request"], words, chat)
        row = runtime.live_flight_checkouts.start_market(
            principal, chat, query, call_key, provider=provider, agency=agency, start_only=True
        )
        sentence = live_chat.describe(row, lang == "zh")
        spoken = sentence
        event = {"type": "flight_checkout", "live_flight_checkout": row}
    if (
        tool not in quote_tools(runtime, principal)
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    return {**event, "message": sentence, "conversation_id": chat.id}, {
        "review_ready": True,
        "spoken_summary": spoken,
        "state": row["state"],
        "saved": False,
    }
