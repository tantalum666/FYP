"""Compare a small shopping list without exporting the personal goal or storing merchant data."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time

from ..shopify_catalog_provider import CatalogQuery
from ..shopify_catalogue import catalogue_reply
from ..store import DomainError
from ..tasks import TaskStep
from ..turn_activity import note_tool
from .agenda import Draft, Missing, local_now, task_for
from .preferences import matches_brand, shopping_defaults


def priced_choices(view, brand):
    offers = [
        r
        for r in view["offers"]
        if r.get("available") is True
        and r.get("currency") == "HKD"
        and r.get("within_budget", True)
        and type(r.get("amount_minor")) is int
        and r["amount_minor"] > 0
    ]
    if not offers:
        return None
    lowest = min(offers, key=lambda r: r["amount_minor"])
    pick = (view["comparison"].get("value_pick") or {}).get("number")
    preferred = [r for r in offers if matches_brand(r, brand)]
    if preferred:
        return lowest, min(preferred, key=lambda r: r["amount_minor"]), "preferred"
    match = next((r for r in offers if r["number"] == pick), None)
    return lowest, match or lowest, "value" if match else "lowest"


def test_requested(brief, words):
    return brief.test_checkout is True or bool(
        re.search(
            r"测试|沙盒|演练|模拟|測試|不要真|test (?:card|pay|order)|sandbox|rehears", words, re.I
        )
    )


def shopping(runtime, principal, chat, brief, scope, facts, zh, words, key, guard):
    def say(en, cn):
        return cn if zh else en

    if not brief.items:
        raise Missing(
            "Which products should I compare together?",
            "清单里要买哪些东西？我会一起查价，算总预算。",
        )
    if runtime.shop_orders.classroom or re.search(
        r"淘宝|京东|亚马逊|拼多多|\b(?:amazon|ebay|taobao|temu)\b|美元|美金|人民币|日元|\b(?:usd|eur|cny|jpy)\b",
        words,
        re.I,
    ):
        raise Missing(
            "I can compare Shopify listings for Hong Kong in HKD.",
            "这份清单按 Shopify 香港市场的港币报价比较，暂不能直接替其他平台核价。",
        )
    title = brief.title or say("Shopping list", "购物清单")
    now = local_now(runtime, scope.timezone)
    due = (
        datetime.combine(brief.day, time.fromisoformat(brief.at or "17:00")) if brief.day else None
    )
    if due and due <= now:
        raise Missing("When will you need the items?", "希望哪天之前买齐？")
    draft = Draft(title)
    test_only = test_requested(brief, words)
    prepared = [
        shopping_defaults(
            facts,
            CatalogQuery(**item.model_dump(), test_checkout=True if test_only else None),
            words=words if len(brief.items) == 1 else "",
        )
        for item in brief.items
    ]
    if len({q.query.lower() + str((q.size, q.color)) for q, _ in prepared}) != len(prepared):
        raise Missing(
            "Please combine identical lines or specify different variants.",
            "清单里有同一款商品。合在一起买几件，还是分成不同规格？",
        )

    def lookup(index):
        query, applied = prepared[index]
        guard()
        try:
            view = runtime.shop_catalogue.search(
                principal,
                chat,
                query,
                f"{key}/item/{index}",
                "zh" if zh else "en",
                brand=applied.get("brand"),
            )
        except DomainError as exc:
            if exc.code not in {
                "SHOPIFY_CATALOG_UNAVAILABLE",
                "SHOPIFY_CATALOG_UNVERIFIED",
                "SHOPIFY_RATE_LIMIT",
                "SHOPIFY_QUOTE_EXPIRED",
            }:
                raise
            return None, None
        guard()
        return view, priced_choices(view, applied.get("brand"))

    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="shopping-list") as pool:
        found = list(pool.map(lookup, range(len(prepared))))
    guard()
    budget = brief.budget_hkd * 100 if brief.budget_hkd else None
    minimum = sum(
        match[0]["amount_minor"] * query.quantity
        for (query, _), (_, match) in zip(prepared, found)
        if match
    )
    complete = all(match for _, match in found)
    extra = None if budget is None else max(0, budget - minimum)
    steps = []
    subtotal = 0
    for (query, applied), (view, pair) in zip(prepared, found):
        label = " · ".join(str(s) for s in (query.query, query.color, query.size) if s)
        steps.append(f"{label} × {query.quantity}")
        item = dict(
            label=label,
            quantity=query.quantity,
            applied=list(applied.values()),
            status="unavailable" if not view else "no_match",
        )
        if view:
            item.update(token=view["token"], count=len(view["offers"]), expires_at=view["expires"])
        if pair:
            cheap, pick, reason = pair
            gap = (pick["amount_minor"] - cheap["amount_minor"]) * query.quantity
            if extra is not None:
                if gap > extra or not complete:
                    pick, reason = cheap, "lowest"
                else:
                    extra -= gap
            cost = pick["amount_minor"] * query.quantity
            subtotal += cost
            item.update(
                status="found",
                number=pick["number"],
                amount_minor=cost,
                lowest_minor=cheap["amount_minor"] * query.quantity,
                reason=reason,
                seller=pick["seller"],
                product=pick["title"],
                rating=pick.get("rating"),
            )
        draft.items.append(item)
    draft.summary = dict(
        complete=complete,
        subtotal_minor=subtotal,
        minimum_minor=minimum,
        test_only=test_only,
        budget_minor=budget,
        over=bool(budget and minimum > budget),
    )
    draft.notes.append(
        say(
            "Shopify listings for Hong Kong. Delivery and taxes are still unknown. Each store checks out separately.",
            "按 Shopify 香港市场在售款比较。运费和税费待核实，各商家分别结账。",
        )
    )
    if not complete:
        draft.notes.append(
            say(
                "Some prices are missing. The subtotal only covers verified rows.",
                "部分商品没有可核实的港币报价，小计只包含已查到的款式。",
            )
        )
    if draft.summary["over"]:
        draft.notes.append(
            say(
                "Even the lowest available combination exceeds the budget.",
                "按本批每项最低价合计，仍然超过预算。",
            )
        )
    if test_only:
        draft.notes.append(
            say("Test checkout only. No live payment.", "仅供开发店测试结账，不会转到真实付款。")
        )
    steps.extend(
        brief.steps
        or [
            say(
                "Verify delivery, tax and return terms before paying",
                "付款前核对到货日期、运费、税费和退换条件",
            )
        ]
    )
    steps.append(say("Verify each order receipt", "逐单核实订单和付款回执"))
    draft.task = task_for(
        title,
        scope.timezone,
        steps,
        due,
        now,
        1440 if brief.prep_minutes is None else brief.prep_minutes,
    )
    note_tool("plan_shopping", "ok" if complete else "partial")
    return draft


def include_items(draft, comparison, zh):
    draft.summary["phase_count"] = len(draft.task.steps)
    draft.items = comparison.items
    draft.notes.extend(comparison.notes)
    draft.summary.update(comparison.summary)
    for item in draft.items:
        text = ("备齐 " if zh else "Prepare ") + item["label"] + " × " + str(item["quantity"])
        if not any(s.title == text for s in draft.task.steps):
            draft.task.steps.append(TaskStep(title=text))
    if draft.replacement:
        from .agenda import preserve_progress

        preserve_progress(draft, draft.replacement)


def unchanged(runtime, principal, chat, earlier, brief, facts, zh):
    """A schedule edit cannot silently switch to a different price or seller."""
    previous_rows = earlier.draft.items if earlier else []
    if earlier and earlier.brief.items == brief.items and len(previous_rows) == len(brief.items):
        for item in previous_rows:
            view = (
                runtime.shop_catalogue.read(principal, chat, item["token"])
                if item.get("token")
                else None
            )
            n = item.get("number")
            if (
                not view
                or not n
                or n > len(view["offers"])
                or view["query"].get("test_checkout", False)
                != bool(earlier.draft.summary.get("test_only"))
            ):
                break
            live = view["offers"][n - 1]
            if (
                live["available"] is not True
                or live["currency"] != "HKD"
                or live["seller"] != item["seller"]
                or live["title"] != item["product"]
                or live["amount_minor"] * item["quantity"] != item["amount_minor"]
            ):
                break
        else:
            keys = {
                "complete",
                "subtotal_minor",
                "minimum_minor",
                "budget_minor",
                "over",
                "test_only",
            }
            note_tool("plan_shopping", "retained")
            return Draft(
                earlier.draft.title,
                items=list(previous_rows),
                summary={k: earlier.draft.summary[k] for k in keys},
                notes=[
                    "沿用原商家和本次报价，有效期不变。运费和税费待核实。"
                    if zh
                    else "Original sellers and price expiry retained. Shipping and taxes are unverified."
                ],
            )
    # After restart only the approved request survives. Without an explicit
    # price request keep its labels and quantities and do not contact a seller.
    items = []
    for item in brief.items:
        query, _ = shopping_defaults(facts, CatalogQuery(**item.model_dump()))
        label = " · ".join(x for x in (query.query, query.color, query.size) if x)
        items.append({"status": "retained", "label": label, "quantity": item.quantity})
    return Draft(
        "",
        items=items,
        summary={
            "complete": False,
            "test_only": bool(brief.test_checkout),
            "budget_minor": brief.budget_hkd * 100 if brief.budget_hkd else None,
        },
        notes=[
            "已保留清单，不沿用旧报价。需要时再重新比价。"
            if zh
            else "List retained without old prices. Ask to compare again for fresh offers."
        ],
    )


def open_item(runtime, principal, chat, item, zh):
    token, number = item.get("token"), item.get("number")
    view = runtime.shop_catalogue.read(principal, chat, token) if token else None
    if not view or not number or number > len(view["offers"]):
        raise Missing(
            "Recheck this list to get a current product quote.", "请重新查价，再打开这件商品。"
        )
    return catalogue_reply(
        view,
        (
            f"清单中选的是当前第 {number} 款，请核对规格和商家。还没下单。可以说「回到购物清单」。"
            if zh
            else f"The list uses option {number}. Check the variant and seller. Say “back to my shopping list” to return."
        ),
        start_at=number,
    )


def inspect_line(runtime, principal, chat, item, line, zh):
    from ..offer_review import OfferChoice
    from ..shopify_catalogue import review_option

    if not item.get("token") or not item.get("number"):
        raise Missing("No current quote for this line.", "这项没有可用的报价，请先重新比价。")
    selected = OfferChoice(category="product", action="inspect", number=item["number"])
    result = review_option(runtime, principal, chat, item["token"], selected, zh)
    if result.get("catalog_handle"):
        result["message"] = (f"清单第 {line} 项。" if zh else f"List item {line}. ") + result[
            "message"
        ]
    return result
