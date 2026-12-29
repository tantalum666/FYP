"""Open, compare and reprice the traveller's original offer without authorizing payment."""

import json
import re
from pathlib import Path

from ..commerce_review import language_for
from .checkout_source import purchase_intent
from .conversation import price
from .nuitee_sandbox import CHANGED_CARD_AMOUNT, PRODUCTION


_FRESH_QUOTE = json.loads(
    (Path(__file__).parents[1] / "data" / "fresh-flight-quote.json").read_text(encoding="utf-8")
)


def describe(view, zh):
    source = view.get("source") or {}
    request = source.get("request") or {}
    route = f"{request.get('origin', '')} → {request.get('destination', '')}"
    dates = " / ".join(v for v in (request.get("departure"), request.get("return_date")) if v)
    state = view["state"]
    if state == "review" and view.get("payment_unavailable"):
        return ("这班的测试付款暂不可用。没有订票，也没有扣款。" if zh else
                "Test payment is unavailable for this fare. Nothing was booked or charged.")
    if state == "retired_supplier":
        return ("这张 LetsFG 报价已归档。提供出发地、目的地和日期，我可以用 Nuitée 重新查价。"
                if zh else "This LetsFG fare is archived. Give me the route and dates to check with Nuitée.")
    if view.get("provider") == PRODUCTION:
        if state == "source" and not view.get("connected"):
            if not view.get("test_search_available"):
                return ("Nuitée 实时票价还没接通。已保留这次行程，没有订票或扣款。"
                        if zh else "Nuitée live fares aren't connected. I kept this itinerary. Nothing was booked or charged.")
            return ("Nuitée 实时票价还没接通。行程已保留，说「走一遍测试」可以按原行程查测试航班。"
                    if zh else "Nuitée live fares aren't connected. Say “use the sandbox” to check test flights for this trip.")
        if any(r.get("reason") == "FLIGHT_NUITEE_PRODUCTION_ACCESS_REQUIRED" for r in view.get("routes", ())):
            return ("Nuitée 没有授权查询这趟航班的实时票价。这次没有订票。"
                    if zh else "Nuitée denied access to live fares for this trip. Nothing was booked.")
        if state == "quote_verified":
            return ("已向 Nuitée 核实这班的行程和总价。目前不能支付真实票款，还没有订票。"
                    if zh else "Nuitée verified the itinerary and total. Live payment isn't available. Nothing was booked.")
        if state == "seller_only":
            return ("Nuitée 尚未核实包含所需托运的总价，可以核对其他班次。"
                    if zh else "Nuitée has not verified the total with the requested baggage. You can check another flight.")
    if cancelled := view.get("cancellation"):
        stage = cancelled.get("stage")
        refunded = cancelled.get("card_refunded_minor")
        if stage == "refunded" and type(refunded) is int:
            return (f"原测试客票已取消，原卡已退 {price(refunded)}。"
                    if zh else f"The original test booking was cancelled. The original card received {price(refunded)}.")
        if stage == "no_cash_due":
            return "原测试客票已取消，供应商确认现金退款为零。" if zh else "The ticket was cancelled with a confirmed zero cash refund."
        if stage == "voucher":
            return "原测试客票已取消，供应商提供旅行抵用额。" if zh else "The airline cancelled the ticket and issued travel credit."
        if cancelled.get("airline_status") in {"CANCELLED","CANCELLED_WITH_CHARGES"}:
            return "航空公司已确认退票，原卡退款仍待核实。" if zh else "The airline confirmed the cancellation. The card refund still needs verification."
        return "退票请求已登记，正在等航空公司确认。" if zh else "The cancellation request is recorded. Airline confirmation is pending."
    if view.get("provider") == "nuitee_sandbox":
        receipt = view.get("receipt") or {}
        if receipt.get("last_verified"):
            return ("暂时无法刷新原订单，卡片保留上次查回的记录。" if zh
                    else "The original order could not be refreshed. The card shows its last verified receipt.")
        if tickets := receipt.get("ticket_numbers"):
            number = ", ".join(tickets)
            pnr = receipt["pnr"]
            if type(receipt.get("charged_minor")) is int:
                amount = price(receipt["charged_minor"])
                if view.get("settlement") == "agency_sandbox":
                    return (f"Nuitée 测试电子客票号 {number}，订座编号 {pnr}。FYP 演示商户已从测试 Visa 扣款 {amount}。" if zh
                            else f"Nuitée test e-ticket {number}, booking reference {pnr}. The FYP test merchant captured {amount} on the test Visa.")
                return (f"测试电子客票号 {number}，订座编号 {pnr}。已核实测试卡扣款 {amount}。" if zh
                        else f"Test e-ticket {number}, booking reference {pnr}. Verified test charge {amount}.")
            if type(receipt.get("held_minor")) is int:
                amount = price(receipt["held_minor"])
                if view.get("authorization_only"):
                    return (
                        f"测试电子客票已签发，票号 {number}，订座编号 {pnr}。Nuitée 航班沙盒只做 {amount} 预授权，流程已完成。"
                        if zh else
                        f"Test ticket {number} issued, booking reference {pnr}. The Nuitée flight sandbox finishes with a {amount} card authorization."
                    )
                return (f"测试电子客票号 {number}，订座编号 {pnr}。测试卡已预授权 {amount}，实扣待核实。" if zh
                        else f"Test e-ticket {number}, booking reference {pnr}. The test card has a {amount} hold; capture is pending.")
            return (f"测试电子客票号 {number}，订座编号 {pnr}。实扣金额待核实。" if zh
                    else f"Test e-ticket {number}, booking reference {pnr}. The capture amount is pending.")
        if state == "source" and not view.get("connected"):
            return "Nuitée 机票沙盒还未连接。" if zh else "The Nuitée flight sandbox is not connected."
        if changed := view.get("revised_terms"):
            current = price(changed["fare_minor"])
            return (f"卖方更改了条件，当前测试票价是 {current}。出票已暂停，请核对最新报价和行李。" if zh
                    else f"The seller changed the terms. The current test fare is {current}. Booking is paused for review.")
        if view.get("reason") == CHANGED_CARD_AMOUNT:
            return ("原测试付款的金额与确认价不符，已暂停出票。" if zh
                    else "The original test payment no longer matches the confirmed fare. Ticketing is paused.")
        labels = {
            "offers": ("这是 Nuitée 沙盒的测试航班，选一班后我会核对含行李总价。", "Select a Nuitée test flight and I’ll verify its fare and bags."),
            "card_pending": ("等待这笔旅客测试卡的确认结果。", "I’m checking the traveller test card."),
            "reconfirm_original": ("原报价和行李条件已恢复。请再确认一次，我会使用原测试付款出票。", "The original terms are available again. Reconfirm the fare to book with the original test payment."),
            "ticketed_payment_pending": ("测试电子客票已签发，扣款仍待支付方核实。", "The test ticket was issued. The card capture still needs verification."),
            "paid_pending_ticket": ("测试卡已扣款，航空公司尚未给出票号。", "The test card was charged. The airline ticket is still pending."),
        }
        if state in labels:
            return labels[state][0 if zh else 1]
    if market := view.get("market"):
        airports = " / ".join(market["destination"])
        if state == "source":
            if not view.get("connected"):
                return "行程已保留，连接 LetsFG 后即可查实时票价。" if zh else "Your itinerary is ready. Connect LetsFG to check live fares."
            return "可以按原行程重新查实时票价。" if zh else "I can search again with the same itinerary."
        if state == "searching":
            if view.get("choices"):
                return ("先把查到的航班放在卡片上，其余报价还在核对。" if zh else
                        "The first fares are in the card. I’m still checking more options.")
            return (f"我正在查飞往 {airports} 的航班。查到的票价会陆续显示在卡片上。" if zh else
                    f"I’m checking flights to {airports}. The first available fares will appear in the card.")
        if state == "market_empty":
            if any(route["state"] in {"unavailable", "expired"} for route in view.get("routes", ())):
                return ("票源未完成这次查询。可以在卡片上重新查询。" if zh else
                        "The supplier couldn’t finish this search. You can retry from the card.")
            return "这次没有查到可核实的航班。可以原条件重试，或换个日期。" if zh else "I couldn’t verify a fare for this search. Retry it or change the dates."
        if state == "offers":
            return "这是查到的航班。选一班后我会重新核价。" if zh else "Here are the flights I found. Select one and I’ll recheck its fare."
    if state == "choose_source":
        return (
            "选一下你刚才看到的 Kiwi 报价，我会按原行程核价。"
            if zh
            else "Choose the original Kiwi quote so I can recheck that itinerary."
        )
    if state in {"no_source", "source_unavailable", "source_changed"}:
        return _FRESH_QUOTE["zh" if zh else "en"]
    if state == "waiting_source":
        return (
            "原航班查询还在进行，结果回来后我会更新这张卡。"
            if zh
            else "The original search is still running. I’ll update this card when its fare arrives."
        )
    if state == "source":
        if view.get("reason") in {
            "offer_expired_or_changed",
            "offer_changed",
            "price_changed",
            "offer_expired",
        }:
            return (
                "卖方报价已变化，请重新核价后再确认。"
                if zh
                else "The seller’s offer changed. Recheck its current terms before confirming."
            )
        if view.get("connected"):
            return (
                f"已找回 {route}（{dates}）的 Kiwi 报价。可以核对 LetsFG 的同程总价。"
                if zh
                else f"I found the original Kiwi quote for {route} on {dates}. You can check the same itinerary with LetsFG."
            )
        return (
            f"已找回 {route}（{dates}）的 Kiwi 报价。连接 LetsFG 后，我可以核对同一行程的可订总价。"
            if zh
            else f"I found the original Kiwi quote for {route} on {dates}. Connect LetsFG so I can check its bookable total for the same trip."
        )
    if state == "searching":
        return (
            "正在核对同一行程、乘客和行李。"
            if zh
            else "I’m checking the same itinerary, passengers and baggage."
        )
    if state == "offers":
        return (
            "这是 LetsFG 的新报价。选中一项后，我会再核对实际总价和行李。"
            if zh
            else "These are new LetsFG offers. Select one and I’ll recheck its total and baggage."
        )
    if state == "review":
        return (
            (
                "条款有变化，请核对新的总价和行李，再确认。"
                if view.get("reason") in {"terms_changed", "review_expired"}
                else "已核对行程和含行李总价。请查看购票确认。"
            )
            if zh
            else (
                "The terms changed. Review the new total and baggage before confirming."
                if view.get("reason") in {"terms_changed", "review_expired"}
                else "I’ve checked the itinerary and total including baggage. Your purchase review is ready."
            )
        )
    if state == "seller_verification":
        return (
            "我正在只读查看这张卖方报价的全程行李和含费总价，完成后会重新核价。"
            if zh
            else "I’m checking the baggage and all-in price on this exact seller listing, then I’ll reprice the original offer."
        )
    if state == "seller_only":
        if (view.get("reason") == "checked_baggage_unverified" and (selected := view.get("selected"))
                and market and market.get("checked_bag_kg")):
            weight = market["checked_bag_kg"]
            return (
                f"已选第 {selected} 班。LetsFG 目前有票价，含每人 {weight} 公斤托运的总价仍待核实。"
                if zh else f"Flight {selected} is selected. LetsFG has a fare, but the total with {weight} kg of checked baggage per person is unverified."
            )
        return (
            "LetsFG 暂未核实原班次和所需行李的总价。我可以查看这张卖方报价的具体条款，再核对原选项。"
            if zh
            else "LetsFG has not verified the original flights and baggage at a payable total. I can inspect the exact seller listing and recheck the offer."
        )
    receipts = {
        "completed": (
            "卖方已核实订座编号和实扣金额。",
            "The seller confirmed the booking reference and captured total.",
        ),
        "bank_approval": (
            "请在银行页面完成验证，然后查回这笔订单。",
            "Complete the bank’s verification, then check this same booking.",
        ),
        "card_required": (
            "卖方需要有效的钱包付款方式。更新后可以重新核价。",
            "The seller requires a payment method. Update the wallet, then recheck the fare.",
        ),
        "missing_details": (
            "卖方需要补充乘客资料，请查看安全表格。",
            "The seller requires additional passenger details. Check the private form.",
        ),
        "failed": (
            "卖方报告购票失败，请核对付款结果。",
            "The supplier reported a failed booking. Check the payment result.",
        ),
        "held": (
            "付款已预授权，仍在等待订座和实际扣款回执。",
            "The payment is on hold. I’m waiting for the reservation and capture.",
        ),
        "needs_attention": (
            "卖方还需要处理原订单，请查看最新进展。",
            "The original booking needs supplier attention. Check its latest status.",
        ),
    }
    return receipts.get(
        state, ("正在核对原订单回执，请勿重复下单。", "I’m checking the original booking receipt.")
    )[0 if zh else 1]


def reply(view, chat, message, language):
    zh = language_for(message, language) == "zh"
    sentence = describe(view, zh)
    if not view.get("cancellation") and _asks_for_refund_estimate(message) and (estimate := view.get("refund_estimate")):
        ceiling = estimate.get("refund_minor")
        if estimate.get("expired"):
            sentence = "上次退票估价已过期，可以在原票上重新查询。" if zh else "The last estimate expired. The original ticket can request a fresh quote."
        elif ceiling is not None:
            sentence = (f"供应商试算这张测试票最多可退 {price(ceiling)}。有效时间和预计退票费在原票卡中。"
                        if zh else f"The supplier estimates a refund of up to {price(ceiling)}. The ticket card shows the expiry and estimated penalty.")
        else:
            sentence = "供应商尚未给出可核实的退款金额，请查看原票的试算。" if zh else "The supplier has not quoted an amount. Check the estimate on the original ticket."
    return {
        "kind": "live_flight_checkout",
        "mode": "local",
        "saved": False,
        "conversation_id": chat.id,
        "message": sentence,
        "live_flight_checkout": view,
    }


def receipt(reply, chat):
    if reply.get("kind") != "live_flight_checkout" or not chat:
        return reply
    return {
        "kind": "live_flight_checkout",
        "live_id": reply["live_flight_checkout"].get("id"),
        "live_scope": {"chat": chat.id, "login": chat.owner, "task": chat.task_id},
        "saved": False,
    }


def replay_scope(runtime, cached, principal, payload):
    if not cached or cached.get("kind") != "live_flight_checkout":
        return None
    from ..conversation import Conversations
    from ..store import DomainError

    scope = cached.get("live_scope") or {}
    if (
        not scope.get("chat")
        or scope.get("login") != Conversations.owner(principal)
        or payload.conversation_id not in (None, scope["chat"])
        or scope.get("task") != payload.task_id
    ):
        raise DomainError("CONVERSATION_NOT_FOUND", 404)
    runtime.personal_context.require_visible(principal)
    return scope["chat"]


def _asks_for_refund_estimate(message):
    topic = re.search(r"退[机機]?票|(?:这|這|那|我的|刚买的|剛買的).{0,8}票.{0,10}退|\b(?:ticket|flight)\b.*\b(?:refund|cancel)|\brefund.*\b(?:ticket|flight)\b", message, re.I)
    question = re.search(r"能|可|多少|费用|費用|手续费|手續費|估|试算|試算|吗|嗎|[?？]|\b(?:how|what|can|estimate|quote)\b", message, re.I)
    return bool(topic and question)


def _asks_for_flight_receipt(message):
    topic = re.search(
        r"电子[客机]?票号|电子客票|電子[客機]?票號|是否出票|出票了[吗嗎]|订座编号|訂座編號"
        r"|(?<![a-z])e-?ticket(?: number)?|flight (?:receipt|payment status)", message, re.I,
    )
    query = re.search(r"查|看看|请给|告诉|告訴|多少|什么|甚麼|吗|嗎|是否|[?？]|check|show|what|read|get", message, re.I)
    new_request = re.search(r"再买|再买一|新订|新訂|另订|another flight|new booking", message, re.I)
    return bool(topic and query and not new_request)


def _last_checkout(runtime, chat):
    last = chat.items[-1] if chat.items else {}
    if last.get("role") != "assistant" or not last.get("operation_id"):
        return None
    with runtime.store.connection() as db:
        saved = db.execute("SELECT result FROM assistant_replies WHERE id=?", (last["operation_id"],)).fetchone()
    ref = json.loads(saved[0]) if saved else {}
    if ref.get("live_scope") == {"chat": chat.id, "task": chat.task_id, "login": chat.owner}:
        return ref.get("live_id")
    return None


def market_follow_up(runtime, principal, chat, words, language, *, allow_current=False, current_id=None):
    """Resolve a choice or a test-card request against the existing market card."""
    from . import itinerary_text
    from .shortlist import plain_offer_selection

    switching = itinerary_text.test_card_switch(words)
    selector = plain_offer_selection(itinerary_text.command_words(words))
    if not switching and selector is None:
        return None
    service = runtime.live_flight_checkouts
    if not current_id:
        from ..offer_review import previous
        reference = previous(chat)
        if reference and reference[0] == "flight":
            current_id = reference[1]
    ident = current_id or _last_checkout(runtime, chat)
    if not ident and (allow_current or (switching and itinerary_text.names_this_flight(words))):
        # A Live response does not create a text operation receipt. Use the
        # newest market card for this same login, conversation and task only.
        if chat.owner != service.owner(principal):
            return None
        rows = service._rows(principal, chat.id)
        if rows and rows[0].get("active") and rows[0].get("market") and rows[0].get("task_id") == chat.task_id:
            ident = rows[0]["id"]
    if not ident:
        return None
    view = service.view(principal, chat.id, ident)
    if not view.get("market"):
        return None
    if switching:
        if view["state"] not in {
            "source", "searching", "offers", "market_empty", "review", "quote_verified",
            "seller_only", "seller_verification", "retired_supplier",
        }:
            return None
        if view.get("provider") == "nuitee_sandbox":
            return reply(view, chat, words, language)
        market = dict(view["market"])
        if view.get("selected") and (source := view.get("source")):
            request = source["request"]
            market.update(origin=[request["origin"]], destination=[request["destination"]])
        return {"market_flight_request": market, "itinerary_seller": words, "saved": False}
    return select_choice(service, principal, chat, view, selector, words, language)


def select_choice(service, principal, chat, view, selector, words, language):
    if view["state"] in {"offers", "review", "quote_verified", "seller_only"} or (
        view["state"] == "searching" and view["choices"]
    ):
        choices = [
            option for option in view["choices"]
            if option["number"] == selector or any(leg["flight"] == selector for leg in option["outbound"])
        ]
        if len(choices) == 1:
            if view["state"] == "searching" and not choices[0].get("payable"):
                return reply(view, chat, words, language)
            view = service.action(principal, chat.id, view["id"], "select", view["version"], choices[0]["number"])
        else:
            result = reply(view, chat, words, language)
            result["message"] = (
                "这次航班列表里没有唯一匹配项，请按显示的序号选择。" if language_for(words, language) == "zh"
                else "That choice didn’t match a single flight. Choose one of the displayed numbers."
            )
            return result
    elif view["state"] != "searching":
        return None
    return reply(view, chat, words, language)


def _intake_turn(runtime, payload, principal, chat, key):
    from . import itinerary_text

    words = payload.message
    last = chat.items[-1] if chat.items else {}
    prior = None
    if chat.flight_intake and last.get("role") == "assistant" and last.get("operation_id") == chat.flight_intake[0]:
        prior = chat.flight_intake[1]
    if itinerary_text.test_card_switch(words):
        if not prior:
            return None
        parsed = prior.get("fields", {}), prior.get("missing", "route"), words
    else:
        parsed = itinerary_text.interpret(words, prior, runtime.store.clock())
    if not parsed or (not prior and itinerary_text.recent_search_declined(chat.items, words)):
        return None
    runtime.personal_context.require_visible(principal)
    fields, missing, seller = parsed
    if not missing:
        return {"market_flight_request": fields, "itinerary_seller": seller, "saved": False}
    chat.flight_intake = key, {"fields": fields, "missing": missing, "seller": seller}
    prompts = {
        "route": ("从哪里出发，飞到哪里？", "Where are you flying from and to?"),
        "departure": ("打算哪天出发？", "What day would you like to depart?"),
        "return": ("这趟往返打算哪天回来？", "What date would you like to return?"),
    }
    return {"kind": "clarify", "mode": "local", "saved": False,
            "message": prompts[missing][0 if language_for(words, payload.language) == "zh" else 1]}


def turn(runtime, payload, principal, chat, *, key=None):
    if not chat or not principal or principal.get("kind") != "owner":
        return None
    if payload.selected_commerce_card or payload.attachment_ids or payload.flight_review or payload.shopping_review:
        return None
    words = payload.message
    flight_topic = re.search(r"[机機]票|航班|退票|\b(?:flight|ticket|airline)\b",words,re.I)
    refund_topic = re.search(r"退[款票]|票款|退到|退了|取消|\b(?:refund|cancel\w*)\b",words,re.I)
    progress = re.search(r"到账|到[帳賬]|退到|退了|退回|实[际際]|實際|进[度展]|進[度展]|状态|狀態|结果|結果|扣了|"
                         r"\b(?:already|status|received|arrived|returned|net|actually)\b",words,re.I)
    if flight_topic and refund_topic and progress:
        service=runtime.live_flight_checkouts
        rows=[r for r in service._rows(principal,chat.id) if r.get("active") and r.get("cancellation") and r.get("task_id")==chat.task_id]
        numbers=set(re.findall(r"(?<!\d)\d{13}(?!\d)",words))
        if numbers:
            rows=[r for r in rows if numbers <= set((r.get("receipt") or {}).get("ticket_numbers") or [])]
        if len(rows)==1:
            row=rows[0]
            view=service.action(principal,chat.id,row["id"],"status",row["version"])
            return reply(view,chat,words,payload.language)
        if len(rows)>1:
            return {"kind":"purchase_history","mode":"local","purchase_filter":"flights","saved":False,
                    "message":"请选择要核对的原客票。" if language_for(words,payload.language)=="zh" else "Choose the ticket to verify."}
    if _asks_for_refund_estimate(payload.message):
        service = runtime.live_flight_checkouts
        rows = [r for r in service._rows(principal, chat.id) if r.get("active") and
                r.get("settlement") == "agency_sandbox" and r["state"] == "completed"]
        zh = language_for(payload.message, payload.language) == "zh"
        if len(rows) > 1:
            return {"kind":"clarify", "saved":False, "message":("这段对话里有多张票，请在要查询的客票上打开「退改条款」。" if zh else
                    "This chat has several tickets. Open Fare conditions on the ticket you want to check.")}
        if rows:
            from ..store import DomainError
            row = rows[0]
            try:
                view = service.action(principal, chat.id, row["id"], "refund_quote", row["version"])
            except DomainError as error:
                if error.code not in {"FLIGHT_REFUND_ESTIMATE_UNVERIFIED", "FLIGHT_NUITEE_REQUEST_FAILED", "FLIGHT_NUITEE_RECORD_EXPIRED"}:
                    raise
                return {"kind":"clarify", "saved":False, "message":("暂未取得这张票的有效退票估价。" if zh else
                        "A verified refund estimate is currently unavailable for this ticket.")}
            return reply(view, chat, payload.message, payload.language)
    # Read only the current conversation's original order. Generic payment or shop
    # questions and a fresh flight search keep their existing routing.
    if _asks_for_flight_receipt(payload.message):
        service = runtime.live_flight_checkouts
        rows = service._rows(principal, chat.id)
        if rows and rows[0].get("provider") == "nuitee_sandbox" and rows[0].get("active") and rows[0].get("card_session"):
            original = rows[0]
            view = service.action(principal, chat.id, original["id"], "status", original["version"])
            return reply(view, chat, payload.message, payload.language)
    if not chat.attachment_ids and payload.calendar_flight_choice is None:
        if continuation := market_follow_up(runtime, principal, chat, words, payload.language):
            return continuation
    if key and not chat.attachment_ids:
        if intake := _intake_turn(runtime, payload, principal, chat, key):
            return intake
    # A plain booking request can refer back to an already attached seller quote.
    # When the desk asks for a new itinerary, bind its next reply to this operation.
    if purchase_intent(words):
        view = runtime.live_flight_checkouts.start(principal, chat)
    else:
        from .itinerary_text import asks_to_search
        from .market_search import explicit_test
        if not asks_to_search(words):
            return None
        if (runtime.flight_bookings.enabled and not runtime.live_flight_checkouts.test_purchase_available
                and explicit_test(words, None)):
            # Preserve the existing model tool for the buyer's enrolled LetsFG sandbox.
            return None
        view = {"state": "no_source", "sources": []}
    if key and view["state"] == "no_source":
        chat.flight_intake = key, {"fields": {}, "missing": "route", "seller": words}
    return reply(view, chat, words, payload.language)
