"""Comparable Shopify prices and review evidence across one short-lived search."""

from statistics import median

from .shopify_catalog_provider import money_unit


def compare_offers(offers, currency, quantity=1):
    """Only compare like currencies. A listed price does not include delivery."""
    offers = [offer for offer in offers if offer.get("available") is True and offer.get("within_budget", True)]
    priced = [offer for offer in offers if offer["currency"] == currency]
    rated = [offer for offer in offers if offer.get("rating")]
    summary = {"priced": len(priced), "rated": len(rated), "count": len(offers)}
    if priced:
        minimum = min(o["amount_minor"] for o in priced)
        summary["lowest_price"] = [o["number"] for o in priced if o["amount_minor"] == minimum]
    for key, metric in (("most_reviewed", "count"), ("highest_rating", "value")):
        if rated:
            maximum = max(o["rating"][metric] for o in rated)
            summary[key] = [o["number"] for o in rated if o["rating"][metric] == maximum]
    # Expose a concrete trade-off instead of converting sparse ratings into a
    # quality score. A seller quoting in a different currency cannot set the gap.
    reviews = [o for o in priced if o.get("rating")]
    # Compare available, rated variants in this currency only. One excellent
    # review alone should not outweigh a much larger body of feedback.
    if len(reviews) >= 3:
        regular_price = median(o["amount_minor"] for o in reviews)
        typical_rating = median(o["rating"]["value"] for o in reviews)
        typical_count = median(o["rating"]["count"] for o in reviews)
        balanced = [
            o for o in reviews if o["amount_minor"] <= regular_price
            and o["rating"]["value"] >= typical_rating
            and o["rating"]["count"] >= typical_count
        ]
        if balanced:
            minimum = min(o["amount_minor"] for o in balanced)
            best = [o for o in balanced if o["amount_minor"] == minimum]
            if len(best) == 1:
                item = best[0]
                summary["value_pick"] = {
                    "number": item["number"], "compared": len(reviews),
                    "subtotal_minor": item["amount_minor"] * quantity,
                    "quantity": quantity, "currency": currency, **item["rating"],
                }
    if len(reviews) >= 2 and len(summary.get("lowest_price", ())) == 1:
        cheap = next(o for o in priced if o["number"] == summary["lowest_price"][0])
        popular = max(reviews, key=lambda o: o["rating"]["count"])
        if (cheap.get("rating") and cheap is not popular and
                sum(o["rating"]["count"] == popular["rating"]["count"] for o in reviews) == 1):
            summary["tradeoff"] = {
                "cheapest": cheap["number"], "alternative": popular["number"],
                "difference_minor": (popular["amount_minor"] - cheap["amount_minor"]) * quantity,
                "currency": currency, "quantity": quantity,
                "cheapest_count": cheap["rating"]["count"], "alternative_count": popular["rating"]["count"],
            }
    return summary


def first_page(rows, query):
    """Keep relevance but surface the compared offers in the initial three rows.

    Assign positions once, before any offer can be displayed. Later rechecks
    may change a price or badge, never the buyer's option numbers.
    """
    if len(rows) <= 3:
        return rows
    offers = [dict(item["offer"], number=i) for i, item in enumerate(rows, 1)]
    stats = compare_offers(offers, query.currency, query.quantity or 1)
    featured = [1]
    if stats["priced"] > 1 and len(stats["lowest_price"]) == 1:
        featured.extend(stats["lowest_price"])
    if pick := stats.get("value_pick"):
        featured.append(pick["number"])
    if tradeoff := stats.get("tradeoff"):
        featured.append(tradeoff["alternative"])
    if stats["rated"] > 1 and len(stats["most_reviewed"]) == 1:
        featured.extend(stats["most_reviewed"])
    original = list(range(1, len(rows) + 1))
    front = set(list(dict.fromkeys(featured + original))[:3])
    return [rows[i - 1] for i in sorted(original, key=lambda i: i not in front)]


def spoken_comparison(view, zh, fallback):
    """Speak one short comparison. The card holds the selection criteria."""
    summary = view["comparison"]
    if pick := summary.get("value_pick"):
        total = pick["subtotal_minor"] * money_unit(pick["currency"])
        lowest = summary.get("lowest_price", [])
        cheapest = next((row for row in view["offers"] if row["number"] in lowest), None)
        count = summary["priced"]
        first = (f"这批有 {count} 款同币种报价。" if zh else
                 f"This batch has {count} prices in {pick['currency']}. ")
        if cheapest and pick["number"] not in lowest:
            low = cheapest["amount_minor"] * pick["quantity"] * money_unit(pick["currency"])
            first += (f"第 {cheapest['number']} 款小计最低，{pick['currency']} {low}。综合评价，" if zh else
                      f"Option {cheapest['number']} has the lowest subtotal at {pick['currency']} {low}. ")
        return (
            first + f"可以先看第 {pick['number']} 款，{pick['quantity']} 件小计 {pick['currency']} {total}，"
            f"{pick['count']} 条评价，平均 {pick['value']:g} 分。运费和税费另计。" if zh else
            first + f"Try option {pick['number']}. For {pick['quantity']} the subtotal is {pick['currency']} {total}, "
            f"rated {pick['value']:g} from {pick['count']} reviews. Delivery and tax are extra."
        )
    if summary["priced"] > 1:
        return comparison_message(view, zh)
    return fallback


def comparison_message(view, zh):
    comparison = view["comparison"]
    currency = view["query"]["currency"]
    if pick := comparison.get("value_pick"):
        total = pick["subtotal_minor"] * money_unit(currency)
        lowest = comparison.get("lowest_price", [])
        delta = ""
        if len(lowest) == 1 and pick["number"] != lowest[0]:
            alt = next(o for o in view["offers"] if o["number"] == lowest[0])
            gap = total - alt["amount_minor"] * pick["quantity"] * money_unit(currency)
            delta = (f"比第 {lowest[0]} 款多 {currency} {gap}" if zh else
                     f"That's {currency} {gap} more than option {lowest[0]}")
            if alt.get("rating"):
                n = alt["rating"]["count"]
                delta += (f"，后者有 {n} 条评价" if zh else
                          f", which has {n} {'rating' if n == 1 else 'ratings'}")
            delta += "。" if zh else ". "
        if zh:
            return (
                f"我会先看第 {pick['number']} 款，{pick['quantity']} 件小计 {currency} {total}，"
                f"评分 {pick['value']:g}/5，共 {pick['count']} 条。{delta}运费和税费另计。"
            )
        return (
            f"I'd start with option {pick['number']}. For {pick['quantity']}, the subtotal is "
            f"{currency} {total}. It has {pick['value']:g}/5 from {pick['count']} ratings. "
            f"{delta}Delivery and tax are extra."
        )
    parts = []
    if comparison["priced"] >= 2 and len(comparison.get("lowest_price", [])) == 1:
        cheapest = comparison["lowest_price"][0]
        parts.append(
            f"按 {currency} 商品价比较，第 {cheapest} 款最低" if zh else
            f"Option {cheapest} has the lowest listed price in {currency}"
        )
    if comparison["rated"] > 1 and len(comparison["most_reviewed"]) == 1:
        popular = comparison["most_reviewed"][0]
        rating = view["offers"][popular - 1]["rating"]
        parts.append(
            f"第 {popular} 款的评价最多，{rating['count']} 条，评分 {rating['value']:g}/5" if zh else
            f"Option {popular} has the most ratings, {rating['count']} averaging {rating['value']:g}/5"
        )
    if not parts:
        return "可比的同币种价格和评价资料有限，请看各款详情。" if zh else "Comparable prices and ratings are limited. Review the individual offers."
    if zh:
        return "，".join(parts) + "。运费和税费要向商家核实。"
    return ". ".join(parts) + ". Shipping and tax need a merchant quote."
