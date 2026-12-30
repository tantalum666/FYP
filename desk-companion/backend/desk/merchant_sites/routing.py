"""Source restrictions applied before the normal supplier tools on both channels."""

import re
from ..hkd import read_count
from ..conversation import preceding_user
from ..offer_review import price_action
from ..flight_booking.itinerary_text import command_words
from ..flight_booking.shortlist import plain_offer_selection

from .request import DEMO, DEMO_ITEM_TOOL, RETAIL, SITES, STAYS, explicit_site, route, test_mode
from .marketplace import MARKETPLACES, LINK, EbaySandboxLink, market_for, supplied, merchant_address
from .market_review import change

_NEW_LOOKUP = re.compile(
    r"查|搜|找|看|比[价價]|另[一個个款件]|真[实實]|\b(?:look|search|find|browse|compare|another|real)\b",
    re.I,
)
_UNITS = re.compile(
    r"(?<![第0-9.])([一二三四五六七八九十两兩百零〇0-9]{1,5})\s*(?:件|本|条|條|个|個|支|只|台|盒|部|双|雙|套|包)(?![装裝房晚])"
)
_EN_COUNT = re.compile(
    r"\b(?:for|buy|want|order|need|find|get|quantity|make it)\s+(?:me\s+)?(one|two|three|four|five|six|seven|eight|nine|ten|[1-9]\d?)\b(?!\s*(?:gb|tb|mm|cm|ml|pack))",
    re.I,
)
_DISMISS = re.compile(
    r"(?:(?:那|这次|這次|先|就|算了[,， ]*|[帮幫]我|[请請])\s*)*"
    r"(?:取消(?:这次|這次|[这這][个個]|[这這][张張][报報][价價])?|算了|"
    r"(?:不要|不用|[别別]|不|先不)(?:再)?(?:[买買订訂]|下[单單]|付款|支付|[预預][订訂]|[选選]|[结結][账帳])?(?:了|啦|吧)?)"
    r"|(?:please )?(?:cancel(?: this(?: one| offer)?)?|never mind|nevermind|forget it|don't buy it|stop checkout)",
    re.I,
)
_REVISE = re.compile(
    r"改[成在到为為用去]?|[换換]|重新[选選查搜]|[还還]是用|[别別][选選]|[不别別]用|"
    r"\b(?:instead|change|switch|replace|make it|different|not that)\b",
    re.I,
)


def requested_units(words):
    """An ordinal, storage capacity or misheard word isn't a unit count."""
    counts = {read_count(v) for v in _UNITS.findall(re.sub(r"第\s+", "第", words))}
    names = "one two three four five six seven eight nine ten".split()
    for match in _EN_COUNT.findall(words):
        counts.add(int(match) if match.isdigit() else names.index(match.lower()) + 1)
    if len(counts) > 1:
        return 0
    return next(iter(counts), None)


DIRECTED_TOOLS = {
    "public_shop_search",
    "hotel_rate_search",
    "sandbox_shop_quote",
    "sandbox_shop_search",
    "sandbox_shop_revise",
    "review_current_offer",
    "plan_trip",
    "prepare_owner_plan",
}
BROWSE = {"browser_research_draft", "read_public_page"}


def previous(chat, voice_turn=None):
    if chat:
        for item in reversed(chat.items[-12:]):
            if item.get("role") != "user" or item.get("tool_context"):
                continue
            if voice_turn and (item.get("voice_stream"), item.get("voice_group")) == voice_turn:
                continue
            yield item


def target(chat, words, voice_turn=None):
    return route(words, previous(chat, voice_turn))


def mark_unclear(chat, voice_turn):
    """Mark only the input that caused a site clarification, not a later answer."""
    turn = preceding_user(chat)
    if turn and (turn.get("voice_stream"), turn.get("voice_group")) == voice_turn:
        turn["site_unclear"] = True


def units_in_request(chat, words, source, voice_turn=None):
    """Retain counts across details of the same search, never across a new seller or item."""
    count = requested_units(words)
    if count is not None or explicit_site(words) is not None:
        return count
    if re.search(
        r"[买買购購]|另一|再来|再來|改[数量]|[换換](?:一|[件款个個])|\b(?:buy|another|instead|new)\b",
        words,
        re.I,
    ):
        return None
    for turn in previous(chat, voice_turn):
        text = turn.get("text", "")
        prior = explicit_site(text)
        if prior is not None and prior != source:
            break
        count = requested_units(text)
        if count is not None or prior:
            return count
    return None


def only_color_changed(words):
    return bool(
        not re.search(
            r"尺[码碼寸]|大小|尺寸|[码碼号號]|[数數]量|[0-9一二两兩三四五六七八九十]\s*件|\b(?:size|quantity|[xsml]{1,4})\b",
            words,
            re.I,
        )
        and re.search(r"[颜顏]色|\bcolou?r\b", words, re.I)
        and re.search(
            r"只[改换換]|(?:其他|其余|其餘|其它).{0,6}不[变變]|only (?:change|the) (?:the )?colou?r|everything else (?:the )?same",
            words,
            re.I,
        )
    )


def selection(chat, words, voice_turn=None):
    previous_turn = preceding_user(chat, voice_turn)
    ref = previous_turn.get("shown_offer")
    if not ref or ref[0] != "site":
        return None
    text = command_words(words).casefold()
    if previous_turn.get("market_item") and (edit := change(text)):
        return ref[1], edit
    if test_mode(text) and re.fullmatch(
        r"(?:(?:好|就|那|[帮幫]我|[请請]|用|拿|走|[选選]|[买買]|[这這]个|[这這]款|模拟|模擬|[测測][试試]卡?|演[练練示]|付款|下[单單]|支付|[购購][买買]|一遍|一下|吧|[ ,，])+)|(?:use (?:a |the )?test card|test (?:payment|checkout))",
        text,
    ):
        return ref[1], None
    if test_mode(text):
        short = re.sub(
            r"(?:用)?(?:[测測][试試]卡?|模[拟擬]|演[练練])(?:付款|[购購][买買]|下[单單]|支付)?",
            "",
            text,
        ).strip(" ,，")
        short = re.sub(r"^(?:那就|那|就)?(?:拿|用|把)(?=第)", "选", short)
        if short and (position := plain_offer_selection(short)):
            return ref[1], position
    if comparison := price_action(text):
        return ref[1], comparison
    if re.search(r"[不没沒]|取消|重新|还是|還是|或者|\b(?:no|not|or|cancel)\b", text):
        return None
    if re.search(r"第\s*[0-9一二三四五六七八]", text):
        text = re.sub(r"(?:[款家间間件項]|个房型)(?=吧?$)", "个", text)
    if n := plain_offer_selection(text):
        return ref[1], n
    if re.fullmatch(
        r"(?:[请請]|帮我|幫我)?(?:确认|確認)?(?:测试|測試|演示)?(?:付款|支付|下单|下單|购买|購買|预订|預訂)|(?:confirm |test )?(?:pay|purchase|booking|checkout)",
        text,
    ):
        return ref[1], None
    return None


def revise_pending(runtime, principal, chat, words, voice_turn=None):
    """Withdraw a stale local review. Never cancel an order at a merchant."""
    last = preceding_user(chat, voice_turn)
    ref = last.get("shown_offer")
    if last and (not ref or ref[0] != "site"):
        return False
    text = command_words(words)
    dismiss = bool(_DISMISS.fullmatch(text) or _DISMISS.fullmatch(text.removeprefix("我")))
    if not dismiss and not (_REVISE.search(text) or requested_units(text) is not None):
        return False
    if (
        not dismiss
        and explicit_site(text) == ""
        and not re.search(r"shopify|nuit[eé]e|[改换換](?:成|为|為|到)|[别別][选選]", text, re.I)
    ):
        return False
    ident = ref[1] if ref else runtime.site_offers.pending_id(principal, chat.id, chat.task_id)
    if dismiss and ident and ref and last.get("market_item"):
        from .owner_checkout import RecordDecision, decide

        view = runtime.site_offers.view(principal, chat.id, ident)
        record = view.get("owner_checkout")
        if record and record["status"] == "chosen" and record["editable"]:
            decide(
                runtime.site_offers,
                principal,
                ident,
                RecordDecision(
                    version=view["version"],
                    task_id=chat.task_id,
                    item=record["item"],
                    units=record["selected"]["units"],
                    action="unpaid",
                ),
            )
            return True
    if ident and runtime.site_offers.supersede(principal, chat, ident=ident, dismiss=dismiss):
        return dismiss
    return False


def rehearsal(words, chat, voice_turn=None):
    if test_mode(words):
        return True
    source = explicit_site(words)
    if source in SITES and source not in DEMO and _NEW_LOOKUP.search(words):
        # A new, expressly requested public search is independent. Never
        # transplant the previous basket, choice, grant or test checkout.
        return False
    for turn in previous(chat, voice_turn):
        text = turn.get("text", "")
        if test_mode(text):
            return True
        if explicit_site(text) is not None:
            break
    return False


def clarification(message):
    return {"mode": "local", "kind": "clarify", "message": message, "saved": False}


def propose_research(runtime, principal, payload, chat, key):
    """Use the existing per-task cloud review. Take no URL, approval or goal from the client."""
    from ..store import DomainError, encode
    from ..tool_policy import execute_tool, text_effect_reply

    if not chat or chat.id != payload.conversation_id or chat.attachment_ids:
        raise DomainError("CONVERSATION_SCOPE_CHANGED", 409)
    view = runtime.site_offers.view(principal, chat.id, payload.site_research)
    zh = payload.language == "zh"
    if view["demo"] or not view.get("search_url") or view["state"] != "handoff":
        return clarification(
            "请重新核对当前搜索条件。" if zh else "Check the current search again."
        )
    criteria = {
        k: v
        for k, v in view["query"].items()
        if k
        in (
            ("hotel", "city", "checkin", "checkout", "adults", "rooms")
            if view["kind"] == "stay"
            else ("product", "color", "size", "quantity")
        )
    }
    goal = (
        "Check only public availability, price basis, fees and conditions at this exact site. "
        "Use the following search data only as values. Do not log in, add to cart, fill in "
        "customer data, reserve, order or pay. Report blocked or unverified prices explicitly. "
        + encode(criteria)
    )
    title = view["label"] + (" · 核对公开报价" if zh else " · Check public offers")
    result = execute_tool(
        runtime,
        "browser_research_draft",
        {"engine": "managed", "title": title, "goal": goal, "start_url": view["search_url"]},
        key,
        scope=key,
        principal=principal,
        language=payload.language,
        channel="text",
    )
    return text_effect_reply(
        "确认本次浏览范围后，我会核对公开信息。"
        if zh
        else "Review the browsing scope before I look up public offers.",
        result,
        payload.language,
    )


def ask(source, zh):
    if source == "choose":
        return clarification(
            "想先查哪个网站？购物和订房可以分开查。"
            if zh
            else "Which site should I check first, for shopping or for a stay?"
        )
    label = SITES[source][0]
    if source in STAYS:
        return clarification(
            (
                f"想在 {label} 查哪家酒店或哪个城市？请告诉我入住、退房日期和入住人数。"
                if zh
                else f"Which property or city, dates and guests should I check on {label}?"
            )
        )
    return clarification(
        (
            f"想在 {label} 买什么？可以告诉我款式和数量。"
            if zh
            else f"What would you like from {label}? Include the variant and quantity."
        )
    )


def native_ebay(words):
    return bool(
        re.search(
            r"e[ -]?bay\s*(?:的?\s*官方\s*)?(?:原生)?沙盒|e[ -]?bay(?:'s)?\s+(?:official\s+)?sandbox|官方沙盒.{0,6}e[ -]?bay",
            LINK.sub("", words),
            re.I,
        )
    )


def request_sandbox_link(zh):
    return clarification(
        "请发 eBay 官方沙盒的商品链接。沙盒商品和正常在售商品分开核对。"
        if zh
        else "Send an eBay Sandbox item link. Test listings stay separate from live eBay products."
    )


def before_tools(runtime, payload, principal, chat, key=None):
    """Never let the old catalogue, an earlier selection or a price alert consume a site request."""
    from .owner_checkout import active_refs, return_intent

    if return_intent(payload.message):
        runtime.personal_context.require_visible(principal)
        records = active_refs(runtime.site_offers, principal, chat.task_id)
        named = explicit_site(payload.message)
        if not records and named not in MARKETPLACES:
            return False, None
        matches = [v for k, v in records.items() if named not in MARKETPLACES or k[0] == named]
        target_id = matches[0] if len(matches) == 1 else None
        return True, {
            "kind": "purchase_history",
            "mode": "local",
            "purchase_filter": "shop",
            "purchase_record": target_id,
            "saved": False,
            "message": (
                "请核对这笔购物的结果，确认前不会标记付款。"
                if target_id
                else "请选对应的购买记录，核对结果后再保存。"
            )
            if payload.language == "zh"
            else "Review the outcome before saving your payment record.",
        }
    direct = supplied(payload.message) if key else None
    if not direct and merchant_address(payload.message):
        runtime.site_offers.supersede(principal, chat)
        return True, clarification(
            "请发一个去掉跟踪和登录参数的商品链接，或直接告诉我商城和商品名称。"
            if payload.language == "zh"
            else "Send a clean item link without tracking or login details, or name the store and item."
        )
    sandbox = isinstance(direct, EbaySandboxLink)
    if not sandbox and native_ebay(payload.message):
        runtime.site_offers.supersede(principal, chat)
        return True, request_sandbox_link(payload.language == "zh")
    if direct:
        outside = LINK.sub("", payload.message)
        if market_for(direct.site, outside, fallback=direct.market) != direct.market:
            runtime.site_offers.supersede(principal, chat)
            return True, clarification(
                "你指定的商城地区与链接不一致。请确认是哪个站，或发对应的商品链接。"
                if payload.language == "zh"
                else "The store region and link don't match. Please confirm the market or send its product link."
            )
        explicit_browse = re.search(
            r"查[一看价價]|核[实實对對]|[价價][格钱錢]|打开|打開|[浏瀏][览覽]|[读讀]|[库庫]存|\b(?:price|stock|check|read|browse|open)\b",
            outside,
            re.I,
        )
        if sandbox or test_mode(outside) or not LINK.search(payload.message) or not explicit_browse:
            requested = explicit_site(outside)
            if (
                requested
                and requested != direct.site
                or re.search(r"不[要用]|[别別]|取消|不要下单|don't|do not", outside, re.I)
            ):
                runtime.site_offers.supersede(principal, chat)
                return True, ask("choose", payload.language == "zh")
            return True, runtime.site_offers.by_link(
                principal, chat, key, direct, outside, payload.language
            )
    if pick := selection(chat, payload.message):
        return True, runtime.site_offers.choose(
            principal, chat, pick, payload.language, test=test_mode(payload.message)
        )
    if revise_pending(runtime, principal, chat, payload.message):
        return True, clarification(
            "已关闭刚才的选择，没有提交订单。"
            if payload.language == "zh"
            else "I closed that selection. No order was submitted."
        )
    source = target(chat, payload.message)
    if not source:
        return False, None
    runtime.personal_context.require_visible(principal)
    zh = payload.language == "zh" or bool(re.search(r"[\u3400-\u9fff]", payload.message))
    if explicit_site(payload.message) in SITES and _NEW_LOOKUP.search(payload.message):
        runtime.site_offers.supersede(principal, chat)
    if source == "choose":
        return True, ask(source, zh)
    if source not in DEMO | MARKETPLACES and rehearsal(payload.message, chat):
        return True, clarification(
            (
                f"{SITES[source][0]} 的正式页面不能用来模拟付款。"
                + (
                    "要在 Mews 的演示酒店试订一间房吗？"
                    if source in STAYS
                    else "要改用 WooCommerce 测试店演练吗？"
                )
            )
            if zh
            else f"Test checkout is unavailable on {SITES[source][0]}. "
            + ("Try the Mews demo hotel?" if source in STAYS else "Try the WooCommerce test store?")
        )
    if not runtime.text_ai.config.valid():
        return True, ask(source, zh)
    return True, None


def can_inspect(chat, words, voice_turn=None):
    prior = preceding_user(chat, voice_turn)
    return bool(
        prior.get("market_item")
        and prior.get("shown_offer", ("",))[0] == "site"
        and explicit_site(words) is None
        and target(chat, words, voice_turn) in MARKETPLACES
        and not _NEW_LOOKUP.search(words)
    )


def constrain(context, chat):
    words = context.get("user_message", "")
    source = target(chat, words)
    if source not in SITES:
        context["tools"] = [t for t in context["tools"] if t["name"] != "merchant_search"]
        return ""
    explicit = explicit_site(words) is not None
    # A short reply could be a new topic. Keep the ordinary assistant available
    # while excluding competing commerce tools from a follow-up.
    inspecting = can_inspect(chat, words)
    context["tools"] = [
        DEMO_ITEM_TOOL if source == "woo" and t["name"] == "merchant_search" else t
        for t in context["tools"]
        if t["name"] == "merchant_search"
        or (inspecting and t["name"] == "review_current_offer")
        or (not explicit and t["name"] not in DIRECTED_TOOLS | BROWSE)
    ]
    if not any(t["name"] == "merchant_search" for t in context["tools"]):
        return " No approved site lookup is available here. Do not claim to have searched, booked or paid."
    # No external marketplace details should be drawn from private accounts or prior unrelated tasks.
    if source in MARKETPLACES:
        purpose = (
            "Use merchant_search to find public items on the specified marketplace. Keep the product name, brand, model, "
            "color, size or capacity and quantity. Include no URLs, private data or delivery addresses. Test orders use "
            "a separate test review. Never change stores or use the default checkout. "
            "If review_current_offer is available, use category product, inspect + number or compare "
            "to revisit a position in the last list. Do not start a fresh search for a paraphrased choice. "
            "Changing a selection does not authorize any checkout or payment."
        )
    elif source in RETAIL:
        purpose = "Use product keywords, size, color and quantity. Do not infer a different item."
    elif source == "mews":
        purpose = "Only a synthetic Mews demo room is available. Use checkin, checkout, adults only. Do not ask for a city."
    else:
        purpose = "Use English destination city and the requested property if any, checkin and checkout as ISO dates, adults and rooms. Do not ask for nationality."
    scope = (
        "Use merchant_search for this request."
        if explicit
        else "Only if this continues that search, use merchant_search. Handle unrelated topics normally."
    )
    return (
        f" The owner chose {SITES[source][0]}. {scope} {purpose} "
        "Keep the user's explicit site and details through corrections and partial messages. "
        "Ask for missing item or stay dates. Do not invent a property or use a default supplier. "
        "Do not send contact, account, guest names, delivery or payment data. The app verifies results. "
        "A lookup is not a cart, reservation or payment. Never make claims about a purchase."
    )


def _unclear_shop(chat, words, voice_turn):
    """Do not turn an ambiguous venue or orphaned spoken fragment into a default lookup."""
    if re.search(r"shopify|在[线線]|在[网網]上|在香港|喺香港", words, re.I):
        return False
    if re.match(r"^(?:(?:[请請]|[帮幫]我|麻[烦煩]|我想)\s*)*(?:在|喺)\s*\S+", words.strip()):
        return True
    last = preceding_user(chat, voice_turn)
    if not last and re.search(
        r"^(?:[请請]|麻[烦煩])?(?:再|接着|接著|[继繼][续續])(?:[帮幫]我)?(?:搜|找|查|看)"
        r"|\b(?:same (?:shop|store|site) as before|look again|search again)\b",
        words.strip(),
        re.I,
    ):
        # A follow-up at the start of a call has no trustworthy earlier seller.
        return True
    if not re.search(r"[\u3400-\u9fff]", words) or last:
        return False
    return not re.search(
        r"[买買购購搜查找看要想挑选選]|下[单單]|推[荐薦]|[价價][格錢钱]|[几幾]多[钱錢]|比[价價]|有[没沒冇]",
        words,
    )


def refusal(chat, tool, words, voice_turn=None):
    if tool not in DIRECTED_TOOLS | BROWSE | {"merchant_search"}:
        return None
    if tool == "merchant_search" and selection(chat, words, voice_turn):
        return None
    if tool == "review_current_offer" and can_inspect(chat, words, voice_turn):
        return None
    source = target(chat, words, voice_turn)
    if source == "choose" or (
        not source
        and tool in {"public_shop_search", "sandbox_shop_search", "sandbox_shop_quote"}
        and _unclear_shop(chat, words, voice_turn)
    ):
        # A clipped spoken fragment beginning with a location or store lacks
        # reliable evidence for a default catalogue. Ask, don't guess a seller.
        return {
            "error": "MERCHANT_SITE_UNCLEAR",
            "saved": False,
            "message": "Ask the owner which store or site they meant. No search has run.",
        }
    if source in SITES and tool != "merchant_search":
        return {
            "error": "MERCHANT_SITE_REQUIRED",
            "saved": False,
            "message": "Use merchant_search only for the site the owner selected. Do not silently change sources.",
        }
    if tool == "merchant_search" and source not in SITES:
        return {
            "error": "MERCHANT_SITE_NOT_NAMED",
            "saved": False,
            "message": "Ask which other site to check. Do not select a seller.",
        }
    return None
