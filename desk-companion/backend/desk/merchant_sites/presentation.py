"""Use the validated rows for both the spoken price and the on-screen comparison."""

import re

from ..shopify_catalog_provider import money_unit
from . import routing
from .marketplace import MARKETPLACES, WHOLE_CURRENCIES
from .market_review import summary as market_summary
from .request import SITES


def message(code, source, zh):
    error = {
        "insufficient": (
            "公开页面显示这款数量不足。尚未提交，请减少数量或重新查询。",
            "The listing shows too few units. Nothing was submitted. Choose fewer or search again.",
        ),
        "dates": (
            "请核对日期和人数。退房要晚于入住，每间房至少一名成人，最多查 30 晚。",
            "Check the dates and guest count. Each room needs an adult. Choose 1–30 nights.",
        ),
        "guests": (
            "这组入住人数暂时不能核实，我没有替你更改人数或预订。",
            "I couldn't check that party. No guest counts were changed or rooms booked.",
        ),
        "demo_property": (
            "Mews 演示只提供指定的虚拟酒店。要改查演示酒店吗？",
            "The Mews demo only offers its fictional hotel. Use that hotel instead?",
        ),
        "test": (
            "这家网站不能在 Alice 里测试付款。我没有打开真实结账。",
            "No test checkout here. I haven't opened a live payment page.",
        ),
        "disabled": (
            "这台服务未连接这家测试商户。没有改用正式交易。",
            "This test merchant isn't connected. No live checkout was started.",
        ),
        "no_result": (
            "没有找到能核实的匹配项。可以换条件再查。",
            "No verified match. Try different conditions.",
        ),
        "busy": (
            "商家暂时限制了查询，请稍后再查。",
            "The site is limiting searches. Try again later.",
        ),
        "error": (
            "这次没能向商家核实报价，尚未下单。",
            "I couldn't verify this price. No order was placed.",
        ),
        "handoff": (
            "我没有核实到价格，已保留条件。请在原网站核对，尚未下单。",
            "No verified price. Check your search at the original site. Nothing was ordered.",
        ),
        "expired": ("这组结果已失效，请重新查询。", "These results expired. Please search again."),
    }
    if code == "details":
        return routing.ask(source, zh)["message"]
    return error[code][0 if zh else 1]


def marketplace_comparison(offers, unit_only):
    """Only name a price winner when all displayed listings have comparable evidence."""
    if len(offers) < 2:
        return None
    missing = sum(x.get("total_minor") is None for x in offers)
    if missing:
        return {
            "zh": f"有 {missing} 项需要在原站核价，暂时无法判断哪项最便宜。",
            "en": f"{missing} need price checks on site. I can't identify the lowest price yet.",
        }
    if len({x.get("condition") for x in offers}) > 1:
        return {
            "zh": "这些商品的成色不同或未注明，请先核对新旧和卖家。",
            "en": "Conditions differ or are unknown. Check the item condition and seller first.",
        }
    return comparison(offers, False, unit_only=unit_only)


def comparison(offers, stay, *, unit_only=False):
    """Only compare the displayed, seller-specific subtotal or full-stay amount."""
    if len(offers) < 2:
        return None
    currency = offers[0]["currency"]
    if any(o["currency"] != currency for o in offers):
        return {
            "zh": "报价币种不同，无法直接判断哪项最便宜。",
            "en": "These prices use different currencies. I can't rank them directly.",
        }
    prices = sorted((offer["total_minor"], i + 1) for i, offer in enumerate(offers))
    (low, first), (next_low, second) = prices[:2]
    if low == next_low:
        return {
            "zh": "最低报价有多项，请核对后按序号选。",
            "en": "Several offers share the lowest price. Check the details and choose by number.",
        }
    saving = (
        f"{currency} {next_low - low:,}"
        if currency in WHOLE_CURRENCIES
        else f"{currency} {(next_low - low) * money_unit(currency):,.2f}"
    )
    basis = "单件参考价" if unit_only else "住宿全程价" if stay else "商品小计"
    label = "unit price" if unit_only else "stay price" if stay else "product subtotal"
    return {
        "lowest": first,
        "zh": f"按本页{basis}，第 {first} 项比第 {second} 项低 {saving}。",
        "en": f"By {label}, option {first} is {saving} less than option {second}, the next lowest.",
    }


def spoken_lookup(view, zh, default):
    """Restate accepted filters only. A superseded caption is not a shipping address."""
    if not view or view["state"] != "handoff" or view["kind"] != "product":
        return default
    query = view["query"]
    site = SITES[view["source"]][0]
    # Do not read back arbitrary product text, addresses, external titles or links.
    colors = {
        "白色": ("白色", "white"),
        "白": ("白色", "white"),
        "white": ("白色", "white"),
        "pure white": ("纯白色", "pure white"),
        "纯白色": ("纯白色", "pure white"),
        "純白色": ("纯白色", "pure white"),
        "灰色": ("灰色", "grey"),
        "gray": ("灰色", "grey"),
        "grey": ("灰色", "grey"),
        "黑色": ("黑色", "black"),
        "black": ("黑色", "black"),
    }
    color = colors.get(query.get("color", "").casefold(), ("", ""))[0 if zh else 1]
    size = query.get("size", "").upper()
    size = size if re.fullmatch(r"(?:X{0,3}[SL]|M|\d{1,4}\s*(?:GB|TB|ML))", size) else ""
    count = (
        ""
        if view.get("unit_only")
        else (f"{query['quantity']} 件" if zh else f"quantity {query['quantity']}")
    )
    terms = ("、" if zh else ", ").join(filter(None, (color, size, count)))
    if not terms:
        return default
    if zh:
        return f"{site}的条件是{terms}。价格还没核实，没有下单。"
    return f"On {site}, I kept {terms}. No verified price and no order placed."


def describe(view, zh):
    n = len(view.get("offers", []))
    name = view["label"]
    if view.get("owner_checkout"):
        if view["owner_checkout"].get("trial"):
            return (
                "这是独立测试付款，请核对收银台原记录。"
                if zh
                else "This is a separate test payment. Check the original payment record."
            )
        return (
            "已打开这次购物记录。请核对原站结果，只有你能确认付款。"
            if zh
            else "Your shopping record is open. Check the store's result. Only you can confirm payment."
        )
    if view["state"] == "expired":
        return message("expired", view["source"], zh)
    if view["state"] == "declined":
        return "这次测试已取消，没有提交。" if zh else "This test was closed without submitting."
    if view.get("market_test") or view["source"] in MARKETPLACES:
        if response := market_summary(view, zh):
            return response
    if view.get("receipt"):
        return (
            "这是已经核实的测试记录，没有真实消费。"
            if zh
            else "This is a verified test record. There was no real charge."
        )
    if view["state"] in {"checking", "unverified"}:
        return "结果待核实，请先查原单。" if zh else "Check the original order before trying again."
    if view.get("issue"):
        return message(view["issue"], view["source"], zh)
    if view["state"] == "offers" and (summary := view.get("comparison")):
        if view["demo"]:
            end = "这是测试报价，尚未提交。" if zh else " Test offers only. Nothing submitted."
        elif view["kind"] == "stay":
            end = (
                "请在预订网站核对房态和条款，尚未预订。"
                if zh
                else " Check terms on the site. No booking yet."
            )
        else:
            end = (
                "运费和税费待核实，尚未下单。"
                if zh
                else " Delivery and taxes are unverified. Nothing ordered."
            )
        return summary["zh" if zh else "en"] + end
    if view.get("unit_only"):
        return (
            "先按单件报价。你想要几件？"
            if zh
            else "These are unit prices. How many would you like?"
        )
    if view["demo"]:
        return (
            f"{name} 有 {n} 个测试选项。选一项核价，确认前不会提交。"
            if zh
            else f"{n} test options on {name}. Choose one to verify. Nothing submitted yet."
        )
    if view["kind"] == "stay":
        return (
            (
                f"通过 trivago 查到 {n} 个住宿报价，按全程价格排列。请在预订网站核对最终条款，尚未预订。"
            )
            if zh
            else f"trivago returned {n} offers, sorted by stay price. Check final terms on the booking site. No reservation yet."
        )
    return (
        f"查到 {n} 个商家目录报价。请在原店核实库存、运费和税费，尚未下单。"
        if zh
        else f"Found {n} catalogue offers. Check stock, shipping and taxes with the seller. No order yet."
    )
