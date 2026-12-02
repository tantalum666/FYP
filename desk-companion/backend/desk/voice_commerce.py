"""Project a classroom voice quote into the same private review used by typed chat."""

from . import hkd
from .flight_booking import live_chat, market_search
from .shop_checkout import conversation as shopping
from .shop_checkout.cart_changes import BasketChange
from .store import DomainError

def available(runtime, principal):
    return bool(
        principal
        and principal.get("kind") == "owner"
        and principal.get("session")
        and runtime.live_flight_checkouts.classroom
        and runtime.personal_context.visible(principal)
    )


def prepare(runtime, principal, chat, call_key, result, words, lang):
    if (
        not available(runtime, principal)
        or not chat
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    if "shop_quote" in result or "shop_revision_request" in result:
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
            spoken = (f"含运费是{price['spoken_zh']}，购物清单已经放进对话。" if lang == "zh" else
                      f"The basket is {price['display']} with delivery. Check the items in the chat.")
        else:
            spoken = "商店的可选商品和含运费价格已经放进对话。" if lang == "zh" else "The chat shows the matching products with delivery."
        event = {"type": "shopping_checkout", "shopping_order": row}
    else:
        if market_search.real_fare_requested(words):
            raise DomainError("FLIGHT_CLASSROOM_TEST_ONLY", 409)
        query = market_search.accepted_airports(result["market_flight_request"], words, chat)
        row = runtime.live_flight_checkouts.start_market(
            principal, chat, query, call_key, agency=True
        )
        sentence = live_chat.describe(row, lang == "zh")
        spoken = sentence
        event = {"type": "flight_checkout", "live_flight_checkout": row}
    if (
        not available(runtime, principal)
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    return {**event, "message": sentence, "conversation_id": chat.id}, {
        "review_ready": True,
        "spoken_summary": spoken,
        "state": row["state"],
        "saved": False,
    }
