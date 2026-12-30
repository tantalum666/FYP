"""Show spoken purchase requests in the same owner review used by typed chat."""

from . import hkd, hotel_rates, offer_review, shopify_catalogue
from .conversation import preceding_user
from .flight_booking import itinerary_text, live_chat, market_search
from .shop_checkout import conversation as shopping
from .shop_checkout.cart_changes import BasketChange
from .store import DomainError
from .trip_planning.brief import TripRequest
from .personal_plans.brief import Brief
from .shopify_comparison import spoken_comparison


QUOTE_RESULTS = {
    "site_query": "merchant_search",
    "personal_request": "prepare_owner_plan",
    "trip_request": "plan_trip",
    "watch_status_request": "price_alert_status",
    "hotel_rate_query": "hotel_rate_search",
    "shopify_query": "public_shop_search",
    "offer_choice": "review_current_offer",
    "shop_quote": "sandbox_shop_quote",
    "shop_revision_request": "sandbox_shop_revise",
    "market_flight_request": "live_flight_search",
}


def quote_tools(runtime, principal):
    if (not principal or principal.get("kind") != "owner" or not principal.get("session")
            or not runtime.personal_context.visible(principal)):
        return frozenset()
    names = {"hotel_rate_search", "review_current_offer", "price_alert_status","plan_trip", "prepare_owner_plan"}
    if not runtime.shop_orders.classroom:
        names.add("public_shop_search")
        names.add("merchant_search")
    if runtime.shop_orders.accepts_new_baskets:
        names.update(("sandbox_shop_search", "sandbox_shop_quote", "sandbox_shop_revise"))
    flights = runtime.live_flight_checkouts
    # Choosing the default supplier does not enrol the desk. Allow the owner
    # to search a connected test source even without an agency payment account.
    available = (
        runtime.letsfg_auth.account().get("connected") if runtime.letsfg_enabled else
        flights.production_rates.account().get("connected") or flights.nuitee.account().get("connected")
    )
    if flights.test_purchase_available or (not flights.classroom and available):
        names.add("live_flight_search")
    return frozenset(names)


def available(runtime, principal):
    return bool(quote_tools(runtime, principal))


def expects_flight_read(chat, words, voice_turn):
    """Hold a response from its first syllable if this utterance needs a fare check."""
    from .flight_booking.preferences import asks_to_reprice
    from .flight_booking.shortlist import plain_offer_selection

    if itinerary_text.expects_fare_lookup(words) or (
        itinerary_text.test_card_switch(words) and itinerary_text.names_this_flight(words)
    ):
        return True
    prior = offer_review.previous(chat, voice_turn)
    if not prior or prior[0] != "flight":
        return False
    # This is a playback guard only. It cannot choose a flight or approve a sale.
    text = itinerary_text.command_words(words)
    return plain_offer_selection(text) is not None or (
        asks_to_reprice(text) and ("价" in text or "價" in text or "total" in text.lower())
    )


def pending_baggage(chat, words, voice_turn):
    caller = preceding_user(chat)
    if not caller.get("awaiting_bag_detail"):
        return None
    shown = offer_review.spoken_offer(chat, voice_turn)
    if shown and shown[0] == "flight" and (weight := itinerary_text.stated_checked_weight(words)):
        return shown[1], weight
    return None


def late_baggage(runtime, principal, chat, words, voice_turn):
    """Use one current voice caption, never an arbitrary older card or supplier ID."""
    details = pending_baggage(chat, words, voice_turn)
    if (not details or chat.attachment_ids
            or "live_flight_search" not in quote_tools(runtime, principal)):
        return None
    ident, weight = details
    return runtime.live_flight_checkouts.add_missing_baggage(principal, chat, ident, weight)


def flight_follow_up(runtime, principal, chat, key, words, lang, *, voice_turn=None):
    if (
        "live_flight_search" not in quote_tools(runtime, principal)
        or not chat
        or chat.attachment_ids
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        return None
    previous = offer_review.previous(chat, voice_turn)
    continuation = live_chat.market_follow_up(
        runtime, principal, chat, words, lang, allow_current=bool(previous and previous[0] == "flight"),
        current_id=previous[1] if previous and previous[0] == "flight" else None,
    )
    if not continuation:
        return None
    if continuation.get("market_flight_request"):
        continuation, _ = prepare(runtime, principal, chat, key, continuation, words, lang)
    return continuation["live_flight_checkout"], continuation["message"]


def shopping_refusal(runtime, chat, tool, words):
    if tool not in {"public_shop_search", "sandbox_shop_search", "sandbox_shop_quote", "sandbox_shop_revise"}:
        return None
    named = shopify_catalogue.seller_intent(words)
    if named == "named":
        return {"error": "SHOP_DIFFERENT_SELLER", "saved": False,
                "message": "The owner named another seller. Ask about that seller's website."}
    test = not runtime.shop_orders.shopify_only and (
        runtime.shop_orders.classroom or shopify_catalogue.test_shop_requested(words)
    )
    if tool == "public_shop_search":
        if test:
            return {"error": "SHOP_USE_TEST_STORE", "saved": False,
                    "message": "Use the requested test shop for this basket."}
        return None
    recent = (turn for turn in reversed(getattr(chat, "items", ())) if not turn.get("tool_context"))
    if named or not (test or shopify_catalogue.recent_test_shop(recent)):
        return {"error": "SHOP_USE_CATALOGUE", "saved": False,
                "message": "Use public_shop_search for ordinary shopping. A test of shopping is not a test store request."}
    return None


def prepare(runtime, principal, chat, call_key, result, words, lang, *, voice_turn=None):
    fare = None
    current_trip = None
    tool = next((name for field, name in QUOTE_RESULTS.items() if field in result), None)
    if (
        tool not in quote_tools(runtime, principal)
        or not chat
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    if tool == "merchant_search":
        from .merchant_sites.presentation import spoken_lookup

        reply = runtime.site_offers.reply(
            principal, chat, call_key, result["site_query"], words, lang, voice_turn=voice_turn
        )
        sentence = reply["message"]
        spoken = spoken_lookup(reply.get("site_review"), lang == "zh", sentence)
        row = {"state": reply["kind"]}
        event = {"type": "site_review", "site_review": reply.get("site_review")}
    elif tool == "prepare_owner_plan":
        from .personal_plans.speech import spoken_line
        reply = runtime.personal_plans.reply(
            principal, chat, runtime.personal_plans.intent(words, chat, voice_turn)
            or Brief.model_validate(result["personal_request"]), words, lang, call_key, voice_turn=voice_turn,
        )
        sentence = reply["message"]
        spoken = spoken_line(runtime, reply.get("personal_plan"), lang == "zh", sentence)
        row = {"state": reply["kind"]}
        if card := reply.get("personal_plan"):
            row["preview_ready"] = card["stage"] == "draft"
        event = {"type": "personal_plan", "personal_plan": reply.get("personal_plan")}
        if reply.get("schedule_options"):
            event["schedule_options"] = reply["schedule_options"]
        if reply.get("catalog_handle"):
            event = {"type": "catalogue_review", "catalog_handle": reply["catalog_handle"]}
        if reply.get("trip_plan"):
            event = {"type": "trip_plan", "trip_plan": reply["trip_plan"]}
    elif tool == "plan_trip":
        reply = runtime.trip_plans.reply(
            principal,
            chat,
            runtime.trip_plans.intent(words, chat, voice_turn)
            or TripRequest.model_validate(result["trip_request"]),
            words,
            lang,
            voice_turn=voice_turn,
        )
        sentence = spoken = reply["message"]
        row = {"state": reply["kind"]}
        if card := reply.get("trip_plan"):
            if card["options"]:
                index = (card["selected"] or 1) - 1
                option = card["options"][index]
                if card["google"] not in {"unavailable", "reconnect"}:
                    current_trip = {
                        "number": index + 1,
                        "selected": bool(card["selected"]),
                        "stops": option["stops"],
                        "price_minor": option["total_minor"],
                        "sandbox": card["environment"] == "sandbox",
                    }
                mode = "沙盒估算" if card["environment"] == "sandbox" else "查询估价"
                if lang == "zh":
                    day = option["departure"]
                    direct = "来回直飞" if not option["stops"] else f"往返中转{option['stops']}次"
                    amount = hkd.amount(option["total_minor"])
                    if amount:
                        day_label = f"{int(day[5:7])}月{int(day[8:])}日"
                        intro = (
                            "改期备选"
                            if "alternative" in card["assumptions"]
                            else "日期要改到"
                            if "date_change" in card["assumptions"]
                            else "已看过日历，"
                            if card["google"] == "checked"
                            else ""
                        )
                        spoken = (
                            f"已选当前第{index + 1}套，{direct}，{mode}{amount['spoken_zh']}，尚未预订。"
                            if card["selected"]
                            else f"{intro}{day_label}去{card['city']}，{direct}，{mode}机酒{amount['spoken_zh']}。"
                        )
                        if option["rushed"]:
                            spoken += "这趟在路上的时间会比玩得久。"
                        if card["google"] == "reconnect":
                            spoken += "请先重新连接Google日历。"
                        elif card["google"] == "unavailable":
                            spoken += "Google日历还没核实。"
        if view := reply.get("live_flight_checkout"):
            event = {"type": "flight_checkout", "live_flight_checkout": view}
        elif view := reply.get("hotel_checkout"):
            event = {"type": "hotel_checkout", "hotel_checkout": view}
        else:
            event = {"type": "trip_plan", "trip_plan": reply.get("trip_plan")}
        if reply.get("trip_parent"):
            event["trip_parent"] = reply["trip_parent"]
        if reply.get("trip_retry"):
            event["trip_retry"] = reply["trip_retry"]
    elif tool == "price_alert_status":
        reply = runtime.price_watches.status(principal, chat.task_id, lang == "zh")
        sentence = spoken = reply["message"]
        row = {"state": "price_watches"}
        event = {"type": "price_alert_status"}
    elif tool in {"public_shop_search", "review_current_offer"}:
        if tool == "public_shop_search":
            reply = shopify_catalogue.present(
                runtime, principal, chat, call_key, result["shopify_query"], lang,
                voice_turn=voice_turn, words=words,
            )
        else:
            choice = offer_review.OfferChoice.model_validate(result["offer_choice"])
            reply = offer_review.review(runtime, principal, chat, choice, lang, voice_turn=voice_turn, words=words)
        sentence = spoken = reply["message"]
        if handle := reply.get("catalog_handle"):
            view = runtime.shop_catalogue.read(principal, chat, handle["token"])
            compare = (result.get("offer_choice") or {}).get("action") == "compare"
            if view and (compare or (tool == "public_shop_search" and not view["query"].get("test_checkout"))):
                spoken = spoken_comparison(view, lang == "zh", sentence)
        row = {"state": reply["kind"]}
        if reply.get("watch_draft"):
            event = {"type": "price_alert_review", "watch_draft": reply["watch_draft"]}
            row = {"state": "review"}
        elif reply.get("site_review"):
            event={"type":"site_review","site_review":reply["site_review"]}
        elif reply.get("live_flight_checkout"):
            row = reply["live_flight_checkout"]
            if (tool == "review_current_offer" and row.get("state") == "review" and row.get("provider") == "nuitee_sandbox"
                    and not row.get("revised_terms") and row.get("reason") not in {"terms_changed", "review_expired"}
                    and (number := row.get("selected")) and choice.action == "inspect"):
                selected = next((o for o in row["choices"] if o["number"] == number), None)
                if selected and selected.get("payable") and selected.get("currency") == "HKD":
                    fare = hkd.amount(selected.get("total_minor"))
                    if fare:
                        sentence = (f"第 {number} 班的测试总价是 {fare['display']}，尚未付款。" if lang == "zh" else
                                    f"The test total for flight {number} is {fare['display']}. No payment yet.")
                        spoken = hkd.present_text(sentence, spoken=lang == "zh")
            event = {"type": "flight_checkout", "live_flight_checkout": row}
        elif reply.get("hotel_checkout"):
            row = reply["hotel_checkout"]
            event = {"type": "hotel_checkout", "hotel_checkout": row}
        else:
            event = {"type": "catalogue_review"}
            if handle:
                event["catalog_handle"] = handle
                # Only the checked, owner-scoped test panel is a handoff.
                # A catalogue, an expired handle or a conflicting selection is not.
                if (view and handle.get("show_test") and view["query"].get("test_checkout")
                        and (view.get("checked_offer") or {}).get("test_checkout_available")):
                    row = {"state": "review"}
                    spoken = ("已切换到测试付款，请在卡片上核对商品和小计。" if lang == "zh" else
                              "Test checkout is ready. Check the item and subtotal on the card.")
    elif tool == "hotel_rate_search":
        from .assistant import AssistantMessage

        payload = AssistantMessage(message=words.strip()[:3000] or "Hotel rates",
                                   language=lang, task_id=chat.task_id)
        hotel = hotel_rates.present(runtime, principal, payload, result["hotel_rate_query"],
                                    chat=chat, key=call_key, voice_turn=voice_turn)
        sentence = spoken = hotel["message"]
        row = {"state": hotel["kind"]}
        event = {"type": "hotel_checkout"}
        if hotel.get("rate_issue"):
            event["rate_issue"] = hotel["rate_issue"]
        if hotel.get("hotel_checkout"):
            event["hotel_checkout"] = hotel["hotel_checkout"]
            count = len(hotel["hotel_checkout"]["options"])
            spoken = (f"查到 {count} 个测试选项，已按总价排序。告诉我选第几项，我就核价。" if lang == "zh" else
                      f"I found {count} test hotel options, sorted by total. Which one should I check?")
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
        query, provider, agency = market_search.prepare_search(
            flights, result["market_flight_request"], words, chat,
        )
        row = runtime.live_flight_checkouts.start_market(
            principal, chat, query, call_key, provider=provider, agency=agency, start_only=True
        )
        # Live can finish the caller's sentence while the supplier is reading.
        # Until this first card is published the normal late-caption handler
        # has no reference. Reconcile only this exact utterance and search.
        if (voice_turn and voice_turn[1] is not None and not chat.attachment_ids
                and row["state"] in {"searching", "offers", "market_empty"}
                and not row["market"].get("checked_bag_kg")):
            caller = preceding_user(chat)
            if (voice_turn == (caller.get("voice_stream"), caller.get("voice_group"))
                    and (weight := itinerary_text.stated_checked_weight(caller["text"]))):
                row = flights.add_missing_baggage(principal, chat, row["id"], weight)
                if row is None:
                    raise DomainError("LIVE_FLIGHT_REVIEW_CHANGED", 409)
        sentence = live_chat.describe(row, lang == "zh")
        spoken = sentence
        event = {"type": "flight_checkout", "live_flight_checkout": row}
    if (
        tool not in quote_tools(runtime, principal)
        or runtime.voice.conversations.entries.get(chat.id) is not chat
    ):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    return {**event, "message": sentence, "conversation_id": chat.id}, {
        "review_ready": (row["state"] == "review" and not row.get("payment_unavailable"))
                        or row.get("preview_ready", False),
        **({"on_screen_plan": "Ready for owner review. No action applied. Speak only spoken_summary."}
           if row.get("preview_ready") else {}),
        "spoken_summary": spoken,
        **({"current_trip":current_trip} if current_trip else {}),
        **({"verified_test_fare_minor": fare["minor"]} if fare else {}),
        "state": row["state"],
        "saved": False,
    }
