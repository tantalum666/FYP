"""Bind merchant-specific review services to the existing ordinary chat lifecycle."""

import re

from . import catalog_keywords, commerce_aftercare, hotel_rates, offer_review, purchase_history, price_watches, shopify_catalogue
from .store import DomainError
from .conversation import preceding_user
from .trip_planning.brief import TripRequest
from .trip_planning.service import previous_id
from .commerce_review import language_for
from .merchant_sites import routing as site_routing
from .flight_booking import calendar_handoff, issued_calendar, preferences
from .flight_booking import conversation as flights
from .flight_booking import shortlist
from .flight_booking import live_chat
from .flight_booking import market_search
from .shop_checkout import conversation as shopping
from .shop_checkout import cart_changes, repeat as repeat_basket


def follow_orders(runtime):
    """Run on the desk even while its conversation surface is closed."""
    for service in (runtime.shop_orders, runtime.flight_bookings, runtime.live_flight_checkouts,
                    runtime.hotel_checkouts):
        try:
            service.follow_one()
        except DomainError as error:
            # A concurrent decision or privacy change invalidates this read.
            if error.code not in {
                "COMMERCE_FOLLOW_SCOPE_CHANGED",
                "SHOP_REVIEW_CHANGED",
                "FLIGHT_REVIEW_CHANGED",
                "LIVE_FLIGHT_REVIEW_CHANGED",
                "LIVE_FLIGHT_NOT_FOUND",
                "HOTEL_NOT_FOUND",
                "HOTEL_REVIEW_CHANGED",
                "SHOP_NOT_FOUND",
                "FLIGHT_NOT_FOUND",
            }:
                raise


def can_resume(runtime, principal, payload):
    filtered = getattr(payload, "catalogue_filter", None)
    selected_shop = payload.shopping_review or getattr(payload, "basket_edit_target", None) or (filtered.review if filtered else None)
    if selected_shop:
        return runtime.shop_orders.can_resume(
            principal, payload.conversation_id, selected_shop, payload.task_id
        )
    if not payload.flight_review and runtime.live_flight_checkouts.can_resume(
        principal, payload.conversation_id, None, payload.task_id
    ):
        return True
    if not payload.flight_review and runtime.hotel_checkouts.can_resume(
        principal, payload.conversation_id, None, payload.task_id
    ):
        return True
    if not payload.flight_review and runtime.site_offers.pending_id(
        principal, payload.conversation_id, payload.task_id
    ):
        return True
    return runtime.flight_bookings.can_resume(
        principal, payload.conversation_id, payload.flight_review, payload.task_id
    ) or (
        not payload.flight_review
        and runtime.shop_orders.can_resume(
            principal, payload.conversation_id, None, payload.task_id
        )
    )


def form_input(payload):
    return any(getattr(payload, field, None) is not None for field in (
        "trip_control", "personal_control",
        "basket_edit_target", "basket_change", "classroom_query", "repeat_shop", "catalogue_filter", "public_shop_query", "price_watch_review", "site_research"
    ))


def validate_form(runtime, payload, principal):
    if not principal or principal.get("kind") != "owner":
        raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
    runtime.personal_context.require_visible(principal)
    selections = (payload.classroom_query, payload.repeat_shop, payload.basket_edit_target, payload.catalogue_filter, payload.public_shop_query,payload.price_watch_review, payload.trip_control, payload.personal_control, payload.site_research)
    if (sum(value is not None for value in selections) != 1
        or payload.shopping_review or payload.flight_review or payload.attachment_ids
        or payload.selected_commerce_card or payload.calendar_flight_choice or payload.flight_calendar_requested
        or payload.voice_steer or payload.voice_origin_ref or payload.steer_run_id or payload.catch_up_ref
        or (payload.basket_change and not payload.basket_edit_target)):
        raise DomainError("AMBIGUOUS_COMMERCE_REVIEW", 409)
    if payload.classroom_query == "browse_shop" and not runtime.shop_orders.accepts_new_baskets:
        raise DomainError("CLASSROOM_COMMERCE_DISABLED", 403)
    if (payload.classroom_query and payload.classroom_query != "browse_shop"
            and not runtime.live_flight_checkouts.test_purchase_available):
        raise DomainError("CLASSROOM_COMMERCE_DISABLED", 403)
    if payload.classroom_query and (
        shopify_catalogue.seller_intent(payload.message) if payload.classroom_query == "browse_shop"
        else market_search.real_fare_requested(payload.message)
    ):
        raise DomainError("AMBIGUOUS_COMMERCE_REVIEW", 409)


def turn(runtime, payload, principal, chat, *, key=None):
    from .personal_plans.brief import Brief
    if getattr(payload,"site_research",None):
        return site_routing.propose_research(runtime, principal, payload, chat, key)
    if (chat and principal and principal.get("kind") == "owner" and not form_input(payload)
            and not payload.attachment_ids and not chat.attachment_ids
            and not payload.selected_commerce_card and not payload.calendar_flight_choice
            and not payload.flight_calendar_requested):
        directed, reply = site_routing.before_tools(runtime, payload, principal, chat, key)
        if directed:
            return reply
    personal = getattr(payload, "personal_control", None)
    if personal and (not chat or chat.id != payload.conversation_id or chat.attachment_ids):
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    if (chat and principal and principal.get("kind") == "owner"
            and (personal or not form_input(payload)) and not payload.attachment_ids
            and not chat.attachment_ids and not payload.selected_commerce_card
            and not payload.flight_calendar_requested and not payload.calendar_flight_choice):
        if personal:
            action = {"refresh": "revise", "reschedule": "revise", "adjust": "revise", "item": "shopping",
                      "habit": "preferences","alternatives":"resume"}.get(personal.action, personal.action)
            brief = Brief(kind=action, number=personal.number, watch=True if action == "trip" else None)
        else:
            brief = runtime.personal_plans.intent(payload.message, chat)
        if brief:
            runtime.personal_context.require_visible(principal)
            return {"kind":"personal_request","mode":"local","saved":False,
                    "personal_request": brief.model_dump(mode="json", exclude_none=True)}
    control = getattr(payload, "trip_control", None)
    if control and (not chat or chat.id != payload.conversation_id or chat.attachment_ids):
        raise DomainError("CONVERSATION_SCOPE_CHANGED",409)
    if (
        chat and principal and principal.get("kind") == "owner"
        and (control or not form_input(payload)) and not payload.attachment_ids
        and not chat.attachment_ids and not payload.selected_commerce_card
        and not payload.flight_calendar_requested and not payload.calendar_flight_choice
    ):
        plan = control.request() if control else runtime.trip_plans.intent(payload.message, chat)
        # The composer may still carry a pending commerce reference when the
        # owner starts a different trip. A bare choice must remain unambiguous.
        if plan and (plan.action == "plan" or not (payload.shopping_review or payload.flight_review)):
            runtime.personal_context.require_visible(principal)
            return {
                "kind": "trip_request", "mode": "local", "saved": False,
                "trip_request": plan.model_dump(mode="json", exclude_none=True),
            }
    if watch:=getattr(payload,"price_watch_review",None):
        try:
            kind,result=runtime.price_watches.review(principal,chat,watch,key)
        except DomainError as problem:
            if problem.code=="PRICE_WATCH_PURCHASE_STARTED":
                return {"kind":"purchase_history","mode":"local","purchase_filter":"all","saved":False,
                        "message":"已打开关联的购买记录。" if payload.language=="zh" else "The linked purchase is in your purchase history."}
            if problem.code not in {"PRICE_WATCH_ABOVE_TARGET","PRICE_WATCH_SOURCE_CHANGED","PRICE_WATCH_EXPIRED","PRICE_WATCH_INACTIVE"}:
                raise
            return {"kind":"clarify","mode":"local","saved":False,"message":(
                "刚核对的条件已变化或超过目标价，请查看价格提醒。" if payload.language=="zh" else
                "The original terms changed or the new total exceeds your target. Check Price alerts.")}
        if kind == "catalog":
            return shopify_catalogue.catalogue_reply(result, (
                "按原条件重新查到了商品。这里是商品小计，运费和税费需另查。" if payload.language == "zh"
                else "Here are fresh matches. Prices exclude delivery and tax."
            ))
        if kind=="shop":
            return {"kind":"shopping_order","mode":"local","saved":False,"shopping_order":result,
                    "message":shopping.describe(result,language_for(payload.message,payload.language))}
        return live_chat.reply(result,chat,payload.message,payload.language)
    if (principal and principal.get("kind")=="owner" and chat and not payload.attachment_ids
        and not payload.selected_commerce_card and not payload.shopping_review and not payload.flight_review
        and not re.search(r"机酒|機酒|机票.{0,5}酒店|酒店.{0,5}机票|去.{2,8}(?:玩|旅行|旅游)|flights? and hotels?",payload.message,re.I)
        and (price_watches.wants_panel(payload.message) or price_watches.requested_target(payload.message))):
        runtime.personal_context.require_visible(principal)
        if price_watches.asks_status(payload.message):
            return runtime.price_watches.status(principal, chat.task_id, payload.language == "zh")
        return price_watches.contextual_draft(
            runtime, principal, chat, offer_review.previous(chat), payload.message, payload.language == "zh"
        )
    edit_target = getattr(payload, "basket_edit_target", None)
    classroom_query = getattr(payload, "classroom_query", None)
    public_query = getattr(payload, "public_shop_query", None)
    keywords = shopify_catalogue.direct_keywords(payload.message)
    if (not public_query and not keywords and chat and principal and principal.get("kind") == "owner"
            and runtime.shop_orders.shopify_only
            and not form_input(payload) and not payload.attachment_ids and not chat.attachment_ids
            and not payload.selected_commerce_card and not payload.shopping_review and not payload.flight_review):
        if catalog_keywords.practice(payload.message):
            runtime.personal_context.require_visible(principal)
            zh = language_for(payload.message, payload.language) == "zh"
            if not runtime.shop_catalogue.dev_orders.enabled:
                return {"kind": "clarify", "mode": "local", "saved": False, "message": (
                    "可以先查真实商品、比较价格。开发店还没接通，暂时不能测试付款。你想买什么？"
                    if zh else
                    "I can look up real products and compare prices. Test payment needs a connected dev store. What would you like?"
                )}
            return {"kind": "clarify", "mode": "local", "saved": False, "message": (
                "可以用真实商品练习，付款只走测试流程。想买什么？颜色、尺码和件数可以分开说。"
                if zh else
                "I'll look up real products and keep checkout in test mode. What would you like? You can add details as we go."
            )}
        if not runtime.text_ai.config.valid():

            prior = preceding_user(chat)
            reference = prior.get("shown_offer")
            catalog = (runtime.shop_catalogue.read(principal, chat, reference[1])
                       if reference and reference[0] == "product" else None)
            public_query = catalog_keywords.offline_lookup(
                payload.message,
                answering=catalog_keywords.practice(prior.get("text", "")),
                previous=catalog["query"] if catalog else None,
            )
    if public_query or (keywords and chat and principal and principal.get("kind") == "owner"
                         and not payload.shopping_review and not payload.flight_review and not payload.attachment_ids):
        if not public_query:
            from pydantic import ValidationError
            try:
                literal = shopify_catalogue.CatalogQuery(query=keywords)
                public_query = catalog_keywords.apparel(literal.query) or literal
            except ValidationError:
                return {"kind":"clarify","mode":"local","saved":False,
                        "message":"请只输入商品关键词。" if payload.language=="zh" else "Enter just the product keywords."}
        runtime.personal_context.require_visible(principal)
        return {"shopify_query":public_query.model_dump(exclude_none=True),"saved":False}
    selected_catalogue = getattr(payload, "catalogue_filter", None)
    if selected_catalogue:
        row = runtime.shop_orders.refine(selected_catalogue, key, principal, chat)
        return {"kind": "shopping_order", "mode": "local", "saved": False, "shopping_order": row,
                "message": shopping.describe(row, language_for(payload.message, payload.language))}
    original = getattr(payload, "repeat_shop", None)
    asks_repeat = (not edit_target and not classroom_query and chat and not chat.attachment_ids
                   and not payload.attachment_ids and not payload.shopping_review and not payload.flight_review
                   and purchase_history.repeats_shop(payload.message))
    if original or (asks_repeat and principal and principal.get("kind") == "owner"):
        lang = language_for(payload.message, payload.language)
        if not original:
            latest = purchase_history.listing(runtime, principal, chat.task_id, "shop", limit=2)["purchases"]
            if (not latest or not latest[0].get("can_repeat") or not latest[0].get("at")
                or len(latest) > 1 and latest[0]["at"] == latest[1]["at"]):
                return {"mode":"local", "kind":"purchase_history", "purchase_filter":"shop", "saved":False,
                        "message": "请从购买记录中选择要重新核价的购物单。" if lang == "zh" else
                                   "Choose the shopping order to price again in Purchase history."}
            original = latest[0]["id"]
        try:
            row = repeat_basket.prepare(runtime, principal, chat, original, key)
        except DomainError as error:
            if error.code in {"PURCHASE_RECORD_CHANGED","PURCHASE_NOT_FOUND","CONVERSATION_SCOPE_CHANGED",
                              "PRIVATE_CONTEXT_HIDDEN","OWNER_SIGN_IN_REQUIRED"}:
                raise
            return shopping.clarify(error.code, lang)
        return {"kind":"shopping_order", "mode":"local", "saved":False, "shopping_order":row,
                "message":shopping.describe(row,lang)}
    local_shop = (not classroom_query and not edit_target and not payload.shopping_review and not payload.flight_review
                  and not payload.attachment_ids and chat and not chat.attachment_ids
                  and principal and principal.get("kind") == "owner" and runtime.shop_orders.accepts_new_baskets
                  and purchase_history.browses_test_shop(payload.message))
    if classroom_query or local_shop:
        if classroom_query == "browse_shop" or local_shop:
            from .shop_checkout.terms import ShopBrowse

            try:
                quote = runtime.shop_orders.prepare(ShopBrowse())["shop_quote"]
            except DomainError as error:
                return shopping.clarify(error.code, language_for(payload.message, payload.language))
            row = runtime.shop_orders.attach(quote, key, principal, chat)
            return {"kind": "shopping_order", "mode": "local", "saved": False,
                    "shopping_order": row, "message": shopping.describe(row, payload.language)}
        view = runtime.live_flight_checkouts.start_market(
            principal, chat, classroom_query, key, agency=True
        )
        return live_chat.reply(view, chat, payload.message, payload.language)
    if edit_target:
        lang = language_for(payload.message, payload.language)
        if payload.basket_change:
            return {"shop_revision_request": payload.basket_change.model_dump(), "saved": False}
        if shopping.owner_decision(payload.message):
            return shopping.clarify("SHOP_EDIT_NOT_PAYMENT", lang)
        # A selected edit box cannot approve a purchase, refund, or another order.
        return None
    if key and payload.shopping_review and payload.message.strip().casefold() in {"recheck this basket","重新核对这份购物清单"}:
        row=runtime.shop_orders.revise(cart_changes.BasketChange(recheck=True),key,principal,chat,payload.message,payload.shopping_review)
        lang=language_for(payload.message,payload.language)
        return {"kind":"shopping_order","mode":"local","saved":False,"shopping_order":row,"message":shopping.describe(row,lang)}
    if (chat and principal and principal.get("kind") == "owner" and not payload.attachment_ids
        and not payload.shopping_review and not payload.flight_review
        and (kind := purchase_history.requested_filter(payload.message))):
        runtime.personal_context.require_visible(principal)
        return {"kind": "purchase_history", "mode": "local", "saved": False, "purchase_filter": kind,
                "message": "已打开购买记录。" if language_for(payload.message, payload.language) == "zh"
                           else "Your purchase history is open."}
    if result := issued_calendar.chat_turn(runtime, payload, principal, chat):
        return result
    if result := calendar_handoff.turn(runtime.flight_bookings, payload, principal, chat):
        return result
    if result := offer_review.turn(runtime, payload, principal, chat):
        return result
    if result := hotel_rates.follow_up(runtime, payload, principal, chat):
        return result
    if result := preferences.chat_turn(runtime, payload, principal, chat):
        return result
    if result := live_chat.turn(runtime, payload, principal, chat, key=key):
        return result
    if result := commerce_aftercare.turn(runtime, payload, principal, chat):
        return result
    if result := shortlist.turn(runtime.flight_bookings, payload, principal, chat):
        return result
    if payload.shopping_review:
        try:
            return shopping.turn(runtime, payload, principal, chat)
        except DomainError as error:
            if error.code!="PRICE_WATCH_PURCHASE_STARTED":
                raise
            return {"kind":"purchase_history","mode":"local","purchase_filter":"shop","saved":False,
                    "message":"同一份到价提醒已经有原单提交，请查看购买记录。" if payload.language=="zh" else
                    "A purchase from this price alert was already submitted. Check the original receipt."}
    if payload.flight_review:
        return flights.turn(runtime, payload, principal, chat)
    if (
        chat
        and principal
        and principal.get("kind") == "owner"
        and runtime.shop_orders.enabled
        and runtime.flight_bookings.enabled
        and runtime.personal_context.visible(principal)
        and payload.message.strip().rstrip("。？?").casefold()
        in {"查一下订单", "查询订单", "订单状态", "查看订单"}
        and runtime.shop_orders.listing(principal, chat.id)
        and runtime.flight_bookings.listing(principal, chat.id)
    ):
        return {
            "mode": "local",
            "kind": "clarify",
            "message": "请指定购物订单或航班订单。",
            "saved": False,
        }
    return shopping.turn(runtime, payload, principal, chat) or flights.turn(
        runtime, payload, principal, chat
    )


def receipt(reply, chat):
    if chat and (reply.get("site_query") or reply.get("site_review")):
        return {"kind": "site_search", "mode": "local", "saved": False,
                "site_id": (reply.get("site_review") or {}).get("id"),
                "site_scope": {"login": chat.owner, "chat": chat.id, "task": chat.task_id}}
    if chat and (reply.get("personal_plan") or reply.get("schedule_options") or reply.get("personal_request")):
        # A retry during preparation must not repeat lookups or persist private arguments.
        return {"kind":"personal_plan","mode":"local","saved":False,
                "personal_id":(reply.get("personal_plan") or reply.get("schedule_options") or {}).get("id","pending"),
                "personal_scope":{"login":chat.owner,"chat":chat.id,"task":chat.task_id}}
    if chat and (trip := reply.get("trip_plan")):
        return {"kind":"trip_plan","mode":"local","saved":False,"trip_id":trip["id"],
                "trip_scope":{"login":chat.owner,"chat":chat.id,"task":chat.task_id}}
    if chat and (hotel := reply.get("hotel_checkout")):
        return {
            "kind": "reply", "mode": "local", "saved": False, "message": reply["message"],
            "hotel_id": hotel["id"], "hotel_scope": {"chat": chat.id, "task": chat.task_id, "login": chat.owner},
        }
    if reply.get("kind") == "real_shop_catalog" and chat:
        return {"kind": "real_shop_catalog", "mode": "local", "saved": False, "message": reply["message"],
                "catalog_handle": reply["catalog_handle"],
                "catalog_scope": {"login":chat.owner,"chat":chat.id,"task":chat.task_id}}
    if reply.get("kind") != "shopping_order" or not chat or not reply.get("shopping_order"):
        return live_chat.receipt(reply, chat)
    order = reply["shopping_order"]
    marker = {
        "kind": "shopping_order", "mode": reply.get("mode", "local"), "saved": bool(reply.get("saved")),
        "shop_id": order["id"], "shop_version": order["version"],
        "shop_scope": {"chat": chat.id, "login": chat.owner, "task": chat.task_id},
    }
    if reply.get("commerce_note"):
        marker.update(commerce_note=True, message=reply["message"])
    return marker


def replay_scope(runtime, cached, principal, payload):
    if cached and (scope := cached.get("trip_scope") or cached.get("personal_scope") or cached.get("site_scope")):
        runtime.personal_context.require_visible(principal)
        if (scope["login"]!=runtime.voice.conversations.owner(principal)
                or scope["task"]!=payload.task_id or payload.conversation_id not in (None,scope["chat"])):
            raise DomainError("CONVERSATION_NOT_FOUND",404)
        return scope["chat"] if scope["chat"] in runtime.voice.conversations.entries else None
    if cached and (scope := cached.get("hotel_scope")):
        service = runtime.hotel_checkouts
        owner = service.owner(principal)
        if scope["login"] != owner or scope["task"] != payload.task_id or payload.conversation_id not in (None, scope["chat"]):
            raise DomainError("CONVERSATION_NOT_FOUND", 404)
        with runtime.store.connection() as db:
            if not service.has_chat(db, owner, scope["chat"], scope["task"], cached["hotel_id"]):
                raise DomainError("CONVERSATION_NOT_FOUND", 404)
        return scope["chat"]
    if cached and "catalog_scope" in cached:
        scope=cached["catalog_scope"]
        if (not principal or runtime.voice.conversations.owner(principal)!=scope["login"] or scope["task"]!=payload.task_id
            or payload.conversation_id not in (scope["chat"],None)):
            raise DomainError("CONVERSATION_NOT_FOUND",404)
        runtime.personal_context.require_visible(principal)
        return scope["chat"] if scope["chat"] in runtime.voice.conversations.entries else None
    if not cached or "shop_scope" not in cached:
        return live_chat.replay_scope(runtime, cached, principal, payload)
    scope = cached["shop_scope"]
    owner = runtime.shop_orders.owner(principal)
    if (scope["login"] != owner or scope["task"] != payload.task_id
        or payload.conversation_id not in (None, scope["chat"])):
        raise DomainError("CONVERSATION_NOT_FOUND", 404)
    with runtime.store.connection() as db:
        if not runtime.shop_orders.has_chat(db, owner, scope["chat"], scope["task"], cached["shop_id"]):
            raise DomainError("CONVERSATION_NOT_FOUND", 404)
    return scope["chat"]


def present(runtime, reply, key, principal, chat, payload, *, cached=False, on_event=None):
    if reply.get("site_query") or reply.get("site_scope"):
        return runtime.site_offers.reply(
            principal, chat, key, reply.get("site_query"), payload.message,
            language_for(payload.message, payload.language), cached=cached,
            reference=reply.get("site_id"), scope=reply.get("site_scope"),
        )
    if reply.get("personal_request") or reply.get("personal_scope"):
        from .personal_plans.brief import Brief
        if not chat or chat.task_id != payload.task_id or payload.attachment_ids:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        result = runtime.personal_plans.reply(
            principal, chat, None if cached else Brief.model_validate(reply["personal_request"]),
            payload.message, language_for(payload.message, payload.language), key,
            control=payload.personal_control, replay=reply.get("personal_id"), on_event=on_event)
        if on_event:
            on_event({"type":"preview", "text":result["message"], "final":True})
        return result
    if reply.get("trip_request") or reply.get("trip_scope"):
        lang = language_for(payload.message,payload.language)
        if not chat or chat.task_id != payload.task_id or payload.attachment_ids:
            raise DomainError("CONVERSATION_SCOPE_CHANGED",409)
        if cached:
            return runtime.trip_plans.replay(principal,chat,reply.get("trip_id"),lang)
        result = runtime.trip_plans.reply(
            principal,chat,TripRequest.model_validate(reply["trip_request"]),payload.message,lang,
            ident=payload.trip_control.id if payload.trip_control else None, on_event=on_event)
        if on_event:
            on_event({"type":"preview", "text":result["message"], "final":True})
        return result
    if reply.get("watch_status_request") is True:
        if not chat or chat.task_id != payload.task_id or payload.attachment_ids:
            raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
        return runtime.price_watches.status(principal, chat.task_id,
                                            language_for(payload.message, payload.language) == "zh")
    if choice := reply.get("offer_choice"):
        return offer_review.review(
            runtime, principal, chat, offer_review.OfferChoice.model_validate(choice),
            language_for(payload.message, payload.language), words=payload.message,
        )
    if request := reply.get("hotel_rate_query"):
        return hotel_rates.present(runtime, principal, payload, request, chat=chat, key=key)
    if cached and "hotel_scope" in reply:
        if not chat:
            raise DomainError("CONVERSATION_NOT_FOUND", 404)
        return {**hotel_rates.reply(reply["message"]), "hotel_checkout":
                runtime.hotel_checkouts.view(principal, chat.id, reply["hotel_id"])}
    if query := reply.get("shopify_query"):
        from .turn_activity import note_tool
        result = shopify_catalogue.present(
            runtime, principal, chat, key, query, language_for(payload.message, payload.language),
            words=payload.message,
        )
        note_tool("public_shop_search","ok" if result["kind"]=="real_shop_catalog" else "unavailable")
        return result
    if cached and reply.get("kind")=="real_shop_catalog":
        runtime.personal_context.require_visible(principal)
        return {k:v for k,v in reply.items() if k!="catalog_scope"}
    if cached and "shop_scope" in reply:
        row = runtime.shop_orders.read(reply["shop_id"], runtime.shop_orders.owner(principal), chat.id)
        note = reply.get("commerce_note") and reply["shop_version"] == row["version"]
        lang = language_for(payload.message, payload.language)
        return {"kind": "shopping_order", "mode": reply["mode"], "saved": reply["saved"],
                "shopping_order": row, "message": reply["message"] if note else shopping.describe(row, lang),
                **({"commerce_note": True} if note else {})}
    if edit := reply.get("shop_revision_request"):
        lang = language_for(payload.message, payload.language)
        try:
            row = runtime.shop_orders.revise(cart_changes.BasketChange.model_validate(edit), key,
                                             principal, chat, payload.message, getattr(payload,"basket_edit_target",None) or payload.shopping_review)
        except DomainError as error:
            if error.code in {"SHOP_REVIEW_CHANGED","PRIVATE_CONTEXT_HIDDEN","CONVERSATION_SCOPE_CHANGED","OWNER_SIGN_IN_REQUIRED"}:
                raise
            return shopping.clarify(error.code, lang)
        return {"kind":"shopping_order","mode":"local","saved":False,"shopping_order":row,"message":shopping.describe(row,lang)}
    if request := reply.get("market_flight_request"):
        try:
            request, provider, agency = market_search.prepare_search(
                runtime.live_flight_checkouts, request, payload.message, chat,
                itinerary_seller=reply.get("itinerary_seller"),
            )
        except DomainError as error:
            if error.code == "FLIGHT_CLASSROOM_TEST_ONLY":
                return {"kind": "clarify", "saved": False, "message": (
                    "当前连接提供的是测试航班，无法核实真实票价。" if language_for(payload.message, payload.language) == "zh"
                    else "The connected test inventory cannot verify a live fare."
                )}
            return {"mode":"local", "kind":"clarify", "saved":False, "error":error.code,
                    "message":flights.failure(error.code,language_for(payload.message,payload.language))}
        if agency and not runtime.live_flight_checkouts.agency_card:
            zh = language_for(payload.message, payload.language) == "zh"
            return {"kind": "clarify", "saved": False, "message": ("这台设备尚未连接课堂测试商户。" if zh else
                    "The classroom test merchant is not connected on this desk.")}
        view = runtime.live_flight_checkouts.start_market(principal, chat, request, key, provider=provider, agency=agency)
        if "itinerary_seller" in reply:
            from .turn_activity import note_tool
            note_tool("live_flight_search", view["state"])
        return live_chat.reply(view, chat, payload.message, payload.language)
    if proposal := reply.get('proposal'):
        if not cached:
            runtime.live_flight_checkouts.bind(principal, chat, proposal)
    if reply.get('live_flight_review'):
        return live_chat.reply(runtime.live_flight_checkouts.start(principal,chat),chat,payload.message,payload.language)
    if cached and reply.get('kind')=='live_flight_checkout':
        ident=reply.get('live_id')
        view=(runtime.live_flight_checkouts.view(principal,chat.id,ident) if ident
              else runtime.live_flight_checkouts.start(principal,chat))
        return live_chat.reply(view,chat,payload.message,payload.language)
    lang = language_for(payload.message, payload.language)
    if cached and reply.get("flight_shortlist_chat"):
        reply = shortlist.recover_review(runtime.flight_bookings, reply, key, principal, chat, payload)
    if request := reply.get("flight_shortlist_review"):
        return shortlist.apply_review(runtime.flight_bookings, request, key, principal, chat, lang)
    if "booked_flight_calendar" in reply:
        return calendar_handoff.preview_from_function(
            runtime.flight_bookings, payload, principal, chat, reply["booked_flight_calendar"]
        )
    choice = getattr(payload, "calendar_flight_choice", None)
    calendar_requested = getattr(payload, "flight_calendar_requested", False) or choice is not None
    if alternatives := reply.get("flight_alternatives"):
        service = runtime.flight_bookings
        if number := alternatives.get("shortlist_number"):
            if cached:
                row = service.shortlists(principal, chat.id).get(number)
                if not row:
                    return {
                        "mode": "local", "kind": "clarify", "saved": False,
                        "flight_shortlist_chat": chat.id,
                        "message": "这份航班清单已关闭。" if lang == "zh" else "That flight shortlist is closed.",
                    }
                alternatives = {**row["shortlist"], "shortlist_number": number, "original": True}
        elif cached and (chat is None or chat.id != payload.conversation_id):
            # Older replies did not bind an unselected menu to its chat or login.
            # Do not import such a reply into a new conversation on an operation retry.
            return {
                "mode": "local", "kind": "clarify", "saved": False,
                "message": "请重新查询这份旧航班清单。" if lang == "zh" else
                "Please search again for the flights from that earlier conversation.",
            }
        elif calendar_requested or alternatives.get("avoid_calendar_conflicts"):
            try:
                alternatives = service.current_alternatives(alternatives, principal)
            except DomainError as error:
                if error.code not in {"FLIGHT_CALENDAR_UNKNOWN", "FLIGHT_CALENDAR_BUSY"}:
                    raise
                return {
                    "mode": "local",
                    "kind": "clarify",
                    "error": error.code,
                    "message": flights.failure(error.code, lang),
                    "saved": False,
                }
        if "search_terms" in alternatives:
            alternatives = service.attach_shortlist(alternatives, key, principal, chat)
        return {
            **reply,
            **({"flight_shortlist_chat": chat.id} if alternatives.get("shortlist_number") else {}),
            "flight_alternatives": alternatives,
            "kind": "clarify",
            "saved": False,
            "message": flights.describe_alternatives(alternatives, lang),
        }
    if reply.get("kind") == "clarify" and str(reply.get("error", "")).startswith("FLIGHT_"):
        return {**reply, "message": flights.failure(reply["error"], lang)}
    for quote_field, result_field, service, render in (
        (
            "sandbox_quote",
            "flight_booking",
            runtime.flight_bookings,
            flights.describe,
        ),
        (
            "shop_quote",
            "shopping_order",
            runtime.shop_orders,
            shopping.describe,
        ),
    ):
        if cached and reply.get(result_field):
            row = service.read(reply[result_field]["id"], service.owner(principal), chat.id)
        elif quote_field in reply:
            quote = reply[quote_field]
            if calendar_requested and result_field == "flight_booking":
                # The owner's selected option carries its constraint even if the
                # model omits the optional field in a refreshed Function call.
                quote = {**quote, "avoid_calendar_conflicts": True}
                if choice is not None:
                    from .flight_booking.provider import matches_choice

                    if not matches_choice(quote, choice):
                        return {
                            "mode": "local",
                            "kind": "clarify",
                            "message": flights.failure("FLIGHT_CHOICE_CHANGED", lang),
                            "saved": False,
                        }
                    quote["search_terms"] = {
                        **choice.model_dump(exclude_none=True),
                        "avoid_calendar_conflicts": True,
                    }
            row = service.attach(quote, key, principal, chat)
        else:
            continue
        result = {k: v for k, v in reply.items() if k != quote_field}
        if cached and reply.get("flight_calendar_link") and result_field == "flight_booking":
            message = calendar_handoff.linked_message(service, row["id"], principal, chat.id, lang == "zh")
            return {**result, result_field: row, "message": message}
        if (
            cached
            and reply.get("commerce_note")
            and row["version"] == reply[result_field]["version"]
        ):
            return {**result, result_field: row}
        result.pop("commerce_note", None)
        return {**result, "kind": result_field, result_field: row, "message": render(row, lang)}
    return reply


def tool_available(runtime, name, *, scoped, principal=None, chat=None):
    if name in {"plan_trip", "prepare_owner_plan", "merchant_search"}:
        return bool(scoped and principal and principal.get("kind") == "owner" and chat
                    and runtime.personal_context.visible(principal))
    if name == "price_alert_status":
        return bool(scoped and principal and principal.get("kind") == "owner" and chat
                    and runtime.personal_context.visible(principal))
    if name == "review_current_offer":
        reference = offer_review.previous(chat)
        return bool(scoped and principal and principal.get("kind") == "owner" and reference
                    and (reference[0] in {"hotel", "product", "flight"}
                         or (reference[0]=="site" and preceding_user(chat).get("market_item")))
                    and not chat.attachment_ids)
    if name == "live_flight_search":
        return scoped and bool(principal and principal.get("kind") == "owner")
    if name == "flight_purchase_review":
        return scoped
    if name == "public_shop_search":
        return scoped and principal and principal.get("kind") == "owner"
    if name in {"sandbox_shop_quote", "sandbox_shop_search"}:
        return scoped and runtime.shop_orders.accepts_new_baskets
    if name == "sandbox_shop_revise":
        return scoped and cart_changes.has_basket(runtime.shop_orders, principal, chat)
    if name == "revisit_flight_shortlist":
        return scoped and runtime.flight_bookings.enabled and runtime.flight_bookings.has_shortlist(
            principal, chat.id
        )
    if name in {"sandbox_flight_quote", "booked_flight_calendar_draft"}:
        return scoped and runtime.flight_bookings.enabled
    return True


def revisiting_shortlist(context):
    return (shortlist.refers_to_options(context.get("user_message", ""))
            and any(tool["name"] == "revisit_flight_shortlist" for tool in context["tools"]))


def context_instructions(runtime, principal, chat, context, *, test_selection=False, edit_target=None):
    message = context.get("user_message", "")
    if not edit_target and not test_selection:
        if instructions := site_routing.constrain(context, chat):
            return instructions
    tools = {tool["name"] for tool in context["tools"]}
    if not runtime.letsfg_enabled:
        tools -= {"sandbox_flight_quote", "revisit_flight_shortlist"}
    public_market = shopify_catalogue.seller_intent(message)
    test_shop = not public_market and not runtime.shop_orders.shopify_only and (
        runtime.shop_orders.classroom or shopify_catalogue.test_shop_requested(message)
    )
    continuing_test_shop = not public_market and shopify_catalogue.recent_test_shop(context.get("turns", ()))
    if runtime.shop_orders.shopify_only:
        tools -= {"sandbox_shop_quote", "sandbox_shop_search"}
    if public_market:
        tools -= {"sandbox_shop_quote","sandbox_shop_search","sandbox_shop_revise"}
    if not test_shop and not continuing_test_shop:
        tools -= {"sandbox_shop_quote", "sandbox_shop_search"}
    if test_shop or public_market == "named":
        tools.discard("public_shop_search")
    if "hotel_rate_search" in tools and hotel_rates.prefers_connect(
        message, context.get("turns", ()),
    ):
        tools -= hotel_rates.BROWSER_TOOLS
    context["tools"] = [tool for tool in context["tools"] if tool["name"] in tools]
    if edit_target:
        service = runtime.shop_orders
        owner = service.owner(principal)
        with service.store.connection() as db:
            row = cart_changes.select_basket(db, owner, chat, edit_target, service.store.clock())
        items, names, limit = cart_changes.current_basket(row)
        context["selected_basket"] = {
            "items": [
                {"product": names.get(item["product"], item["product"]), "quantity": item.get("quantity", 1)}
                for item in items
            ],
            "currency": "HKD",
            "budget_minor": limit,
        }
        context["tools"] = [tool for tool in context["tools"] if tool["name"] == "sandbox_shop_revise"]
        return "The owner selected Edit basket. Interpret this message against selected_basket. Only revise or recheck its prices, and ask if the intended change is unclear."
    if "live_flight_search" in tools:
        checkout = runtime.live_flight_checkouts
        classroom = checkout.classroom or market_search.nuitee_test_requested(
            message, chat, classroom=True, enrolled=checkout.test_purchase_available,
        )
        nuitee = classroom or market_search.nuitee_test_requested(message, chat)
        sandbox = test_selection or (not classroom and market_search.explicit_test(message, chat) and not nuitee)
        # The owner can still work with legacy test bookings or a pinned test shortlist.
        if runtime.letsfg_enabled and (sandbox or revisiting_shortlist(context)):
            tools.discard("live_flight_search")
        else:
            tools.discard("sandbox_flight_quote")
        context["tools"] = [tool for tool in context["tools"] if tool["name"] in tools]
    if revisiting_shortlist(context):
        # The desk has the original search and checks the calendar locally. Earlier
        # chat turns and calendar draft previews may contain private appointments.
        tools -= {"sandbox_flight_quote", "calendar_query", "flight_purchase_review"}
        context["tools"] = [tool for tool in context["tools"] if tool["name"] in tools]
        for field in context.keys() - {"user_message", "language", "tools", "now", "timezone"}:
            del context[field]
    instructions = []
    if "prepare_owner_plan" in tools:
        instructions.append(
            "Use prepare_owner_plan FIRST for scheduling work before a deadline, planning a meal, "
            "a list of multiple purchases, ongoing trip preparation/price alerts, saved plan status, "
            "or category-specific personal defaults. Include a short practical checklist in the user's language. "
            "For a meal or project that includes purchase requests, put the named products in items of that same call. "
            "No additional tool in the same turn. This previews only. A standalone single purchase uses public_shop_search. "
            "For a new travel wish, use plan_trip first, even when no dates are known.")
        if (last := offer_review.previous(chat)) and last[0] == "personal":
            instructions.append("For changes to the current plan preview use prepare_owner_plan kind revise. Omit unchanged facts.")
    if "plan_trip" in tools:
        instructions.append(
            "For a general trip wish such as 想去东京玩 or coordinated travel, call plan_trip first. "
            "The destination alone is enough. It checks free dates and compares return flights with accommodation. "
            "Do not ask for dates or preferences as prerequisites. Do not use browser research or multiple "
            "single-product searches. Respect explicit dates, origin, party, price and timing, even in reverse order."
        )
        if previous_id(chat):
            instructions.append("The previous turn has a travel plan. Adjust only the changed fields with plan_trip action revise.")
    if "price_alert_status" in tools:
        instructions.append(
            "Use price_alert_status for the owner's existing price alerts, including after a "
            "topic change, not a new search. Do not infer monitoring from a draft or a prior chat."
        )
    if "review_current_offer" in tools and (reference := offer_review.previous(chat)):
        instructions.append(
            f"The last displayed list is a {reference[0]} list. Use review_current_offer to compare "
            "it or inspect the owner's choice, including paraphrases of a displayed position. "
            "For a price alert on a product search, flight or selected room use review_current_offer with action "
            "price_alert. Not buying now is compatible with watching prices. Starting the alert "
            "requires confirmation on screen. Do not search again just to open the alert review. "
            "Use product_reference for the prior recommendation or selected seller and quantity "
            "for a changed count. Other changed requirements need a new search. "
            "Never assume a position or authorize payment."
        )
    if "hotel_rate_search" in tools:
        instructions.append(
            "Use hotel_rate_search for ordinary hotel booking, price or availability requests. "
            "Use the public browser for a hotel only when the owner explicitly asks for that website. "
            "If Nuitée cannot quote, report its actual result. Ask for missing check-in, "
            "check-out, destination, adults or traveller nationality. Never infer nationality from language "
            "or location. Keep a named hotel as hotel_name in English when the owner specifies "
            "a property. When the owner asks to test the same hotel request, carry its existing "
            "destination, hotel, dates and guests forward. A reply containing only the hotel name "
            "continues the current request and its test mode. Interpret the meaning in any word order, "
            "including rehearsals or checking with pretend data. Set environment to sandbox when "
            "this stay is a test, including when the latest turn only adds a detail. Use production "
            "when the owner explicitly asks for real prices. Only the desktop quote result can "
            "establish provider access and prices. Ask one concise question about only the "
            "missing details. The conversation can show a sandbox "
            "hotel card to select a room and confirm a Stripe test payment here. "
            "This query supports one room and prices in HKD."
        )
    if "public_shop_search" in tools:
        if runtime.shop_orders.shopify_only:
            instructions.append(
                "Shopify is the only store for new purchases. For a shopping rehearsal, search real "
                "products using public_shop_search with test_checkout=true. Carry that flag across "
                "clarifications. A separate Shopify development checkout tests only the selected "
                "subtotal, never places an order with the seller. Use review_current_offer with "
                "test_checkout to explain or resume this step for an already displayed item."
            )
        instructions.append(
            "Use public_shop_search for ordinary shopping and product comparisons. It looks up actual "
            "Shopify sellers. Carry the current product details from prior messages when the owner adds "
            "a color, size, quantity or budget. Interpret natural wording and ask one short question "
            "if there is no product to search. Send product details, the delivery country and "
            "currency, and any explicit budget in minor units. Use max_total_minor for the whole "
            "basket and max_unit_minor for an explicit per-item cap. Supply the requested quantity, color "
            "and size as structured fields when known. Translate clothing options to the provider's "
            "English labels, such as White and XL. Never send contact details. "
            "Confirm the delivered total with the original merchant after the owner chooses a variant. "
            "Continue a separately chosen simulated purchase only when these are its follow-up details. "
            "A request to try the shopping feature alone still searches real items. "
            "A Shopify test payment needs an enrolled development store with its own test gateway. "
            "The live Shopify merchant quote remains bound to the live seller."
        )
    elif public_market == "named":
        instructions.append("Use the owner's named public retailer or URL in the existing reviewed browser research. Keep its original source; the classroom test store cannot verify that seller.")
    if "live_flight_search" in tools:
        instructions.append(
            "For a new flight search (including test fares) call live_flight_search with HKD fares using the itinerary "
            "from this conversation in ONE Function call. For a multi-airport city use physical airport codes, "
            "ask once if a preference matters. If the owner accepts either airport (都行/都可以/either), use ALL "
            "physical IATA codes from the preceding question in the appropriate array. Carry forward the date, "
            "passenger count, checked baggage and constraints. Set environment to sandbox for rehearsals, "
            "and keep it across replies about this trip. Resolve relative dates in the owner's time zone. "
            "Never turn airport flexibility into selection or payment. Ask only for a missing requirement. "
            "Never substitute fictional fares. The supplier and secure checkout verify total, baggage and consent."
        )
    if "live_flight_search" in tools and classroom:
        instructions.append("This request uses the FYP test merchant. Use live_flight_search for Nuitée Air test inventory. Label these fares and tickets as sandbox. Search and selection never authorize payment. The private review shows the FYP test Visa before purchase.")
    elif "live_flight_search" in tools and market_search.nuitee_test_requested(message, chat):
        instructions.append("The owner explicitly selected the Nuitée test environment. Use live_flight_search once to open that private sandbox review. Only the owner's in-chat test Visa confirmation can start payment.")
    if "flight_purchase_review" in tools:
        instructions.append(
            "Use flight_purchase_review to reopen a previous flight request or switch its itinerary to test fares. "
            "Use review_current_offer when available for a comparison or a specific displayed choice. "
            "Its original linked quote, checked baggage, dates and passenger count govern. "
            "Only switch to test inventory when explicitly requested. Only the owner can purchase in the private checkout review."
        )
    if runtime.shop_orders.enabled and not public_market:
        if "sandbox_shop_search" in tools:
            instructions.append("When the owner explicitly chooses the test shop, use sandbox_shop_search to browse that shop. Continue its test mode on related follow-up details.")
        if "sandbox_shop_quote" in tools:
            instructions.append("Use sandbox_shop_quote only for that explicit simulated purchase. Give every exact product, quantity and required option, plus any budget. Keep the same product family and only allowed quantities when proposing other options.")
        if "sandbox_shop_revise" in tools:
            instructions.append("For 'add another', 'also include', 'remove', 'make that two', '再加', '改成', '去掉' or a changed budget on the open basket, call sandbox_shop_revise. Specify only the requested changes, keep untouched lines, and omit the budget unless the owner changes it. A fresh checkout is separate from an amendment.")
        orders = runtime.shop_orders.listing(principal, chat.id)
        if orders:
            context["test_shop_orders"] = [
                {k: row[k] for k in ("quote", "state", "receipt")} for row in orders[:3]
            ]
            instructions.append(
                "For existing test orders use the matching receipt. Its net deducts only settled refunds. "
                "Report pending funds separately and mark historical amounts. Only local merchant and "
                "payment receipts can confirm cancellation or refund. The owner decides whether to pay, "
                "accept a substitute, refund or approve a revision."
            )
    if runtime.flight_bookings.enabled:
        if "revisit_flight_shortlist" in tools:
            instructions.append(
                "Use revisit_flight_shortlist for earlier flight options, including choosing one "
                "by its original number. It checks the calendar locally when requested. "
                "Ask the desk to show the options if the choice is unclear."
            )
        if "revisit_flight_shortlist" in tools or (
            tools & {"live_flight_search", "sandbox_flight_quote"} and (
                shortlist.flight_request(message) or
                any(shortlist.flight_request(turn.get("text", "")) for turn in chat.items[-2:])
            )
        ):
            # The fare service reads the calendar locally. Its Session needs neither
            # the automatic agenda snapshot nor previews of local calendar drafts.
            context.pop("calendar", None)
            context.pop("initiative", None)
            for approval in context.get("pending_approvals", ()):
                if approval["kind"] in {"create", "change"}:
                    approval.pop("preview", None)
        if rows := flights.prompt_context(runtime, principal, chat):
            context["test_flight_bookings"] = rows
            instructions.append(
                "For questions about these existing LetsFG test bookings use their verified states. Only a completed record with a PNR and captured amount confirms a simulated booking. Stopping an in-progress order and refunding an issued ticket are different. Only a verified supplier read can establish a released hold. Do not create another quote to check an existing order. To put a booked itinerary on the desk calendar, use booked_flight_calendar_draft so its supplier record determines the times and a separate owner review can save it."
            )
        if "sandbox_flight_quote" in tools:
            instructions.append(
                "For an owner asking to book a flight (订票 or 订航班), use sandbox_flight_quote for its initial test fare. When the owner asks to avoid their schedule, set avoid_calendar_conflicts=true. The fare Function compares locally, so this comparison does not need a separate calendar_query. Keep it on when rechecking that choice. Only the owner can approve. Distinguish booking from real-market fare research and ask if the itinerary is unclear."
            )
    if instructions:
        instructions.append("Sandbox checkout totals are in HKD minor units. Keep the owner's shopping budget in its original currency.")
    return "\n".join(["", *instructions]) if instructions else ""
