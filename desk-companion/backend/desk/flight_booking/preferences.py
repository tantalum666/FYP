"""Compare eligible whole-party fares and travel time on the same current search."""

from datetime import datetime
import json
import re

from ..store import DomainError
from .timetable import travel_summary as moments


METRICS = {"price", "duration", "both"}


def ranked(service, row, metric, nonstop=False):
    if metric not in METRICS or not row.get("market"):
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
    routes = row.get("route_searches") or []
    incomplete = sum(
        1 for r in routes if r.get("state") not in {"offers", "no_verified_offer", "no_offers"}
    )
    if row["state"] == "searching" or any(
        r.get("state") in {"searching", "queued"} for r in routes
    ):
        return {"state": "searching", "metric": metric, "choices": []}
    options = []
    for i, offer in enumerate(row.get("offers") or [], 1):
        if not service._payable(row, offer):
            continue
        expires = offer.get("expires_at")
        if expires:
            try:
                end = datetime.fromisoformat(expires)
                if not end.tzinfo or end <= service.store.clock():
                    continue
            except (TypeError, ValueError):
                continue
        travel = moments(offer)
        if not travel:
            continue
        seconds, stops = travel
        if nonstop and stops:
            continue
        legs = offer["outbound"]
        options.append(
            {
                "number": i,
                "currency": offer["currency"],
                "amount_minor": offer["total_minor"],
                "seconds": seconds,
                "stops": stops,
                "origin": legs[0]["origin"],
                "destination": legs[-1]["destination"],
                "adults": offer["passenger_count"],
                "bag_kg": offer.get("checked_bag_kg"),
            }
        )
    if not options:
        return {"state": "no_verified_choice", "metric": metric, "nonstop": nonstop, "choices": []}
    result = []
    for criterion in ("price", "duration") if metric == "both" else (metric,):
        key = (
            (lambda o: (o["amount_minor"], o["stops"], o["seconds"], o["number"]))
            if criterion == "price"
            else (lambda o: (o["seconds"], o["amount_minor"], o["stops"], o["number"]))
        )
        winner = min(options, key=key)
        result.append({**winner, "criterion": criterion})
    return {
        "state": "compared",
        "metric": metric,
        "nonstop": nonstop,
        "eligible": len(options),
        "supplier_matches": sum(r.get("matched_count", len(r.get("offers") or [])) for r in routes),
        "incomplete_routes": incomplete,
        "choices": result,
    }


def compare(service, principal, row, metric, pick=False, nonstop=False):
    if (
        not row.get("active")
        or not row.get("market")
        or row.get("approved_minor") is not None
        or row["state"] not in {"searching", "offers", "review", "seller_only"}
    ):
        raise DomainError("FLIGHT_LIVE_REVIEW_CHANGED", 409)
    result = ranked(service, row, metric, nonstop)
    candidates = {c["number"] for c in result["choices"]}
    if not pick or len(candidates) != 1:
        return {**service._view(row), "fare_comparison": result}
    # A preference permits repricing only. The ordinary financial decision still
    # binds the final price, baggage, passengers and original supplier.
    for _ in range(2):
        number = candidates.pop()
        service._refresh_offer(principal, row, number)
        if row["state"] not in {"review", "seller_only"}:
            return service._view(row)
        current = ranked(service, row, metric, nonstop)
        candidates = {c["number"] for c in current["choices"]}
        if row["state"] == "review" and candidates == {number}:
            return {**service._view(row), "fare_comparison": {**current, "selected": number}}
        if len(candidates) != 1:
            break
    # Repricing changed the ranking. Drop the selection before showing the new
    # comparison so an earlier "cheapest" label cannot authorize this fare.
    service._write(
        principal, row, state="offers", selected=None, source=None, receipt={}, reason=None
    )
    return {
        **service._view(row),
        "fare_comparison": {**ranked(service, row, metric, nonstop), "changed": True},
    }


_PRICE = re.compile(
    r"最(?:便宜|便宜的|平|低(?:价|價|总价|總價)?)|cheapest|lowest (?:all.in |total )?(?:fare|price|cost)",
    re.I,
)
_TIME = re.compile(
    r"最快|最短|最省时间|最省時間|fastest|shortest (?:travel time|flight|journey|itinerary)", re.I
)
_PICK = re.compile(
    r"^(?:请|請|麻烦|麻煩|帮我|幫我|替我|直接|就|先|给我|給我|\s)*[选選挑]|(?:帮我|幫我|那就|就|替我|我来|我來)[选選挑]|就要|\b(?:choose|pick|select|go with)\b",
    re.I,
)
_REPRICE = re.compile(r"(?:重新|再)[报報][价價]|\bre-?(?:price|quote)\b", re.I)
_CHECK = re.compile(
    r"(?:重新|再)?(?:核[对對实實]?|[复複覆]核|查)(?:一下|下|一次)?|\b(?:re-?check|verify|check)\b", re.I
)
_PRICE_LABEL = re.compile(r"[价價]|\b(?:fare|price|cost|total)\b", re.I)
_WHICH = re.compile(r"哪|\bwhich\b", re.I)
_DIRECT = re.compile(r"直飞|直飛|不要中转|不要中轉|不转机|不轉機|non.?stop|direct flight", re.I)
_FLIGHT = re.compile(
    r"航班|[机機]票|哪(?:一)?(?:班|趟)|直飞|直飛|\b(?:flight|fare|itinerary)\b", re.I
)

# This shortcut only compares the existing choices. An unfamiliar qualifier
# (city, airline, cabin, day, spending limit) belongs to normal trip planning.
_COMPARISON_WORDS = re.compile(
    r"算上|包含|含|行李|托[运運]|整[单單]|全程|含税|[票总總][价價]|[价價][钱錢格]?|在途|旅程|用[时時]|"
    r"所需|[时時][间間]|之前|以前|上次|[刚剛]才|[刚剛][刚剛]|原[来來]|[这這]些|上面|其中|里面|"
    r"推荐|推薦|直接|[帮幫給给]我|[请請]|麻[烦煩]|替我|[选選擇择挑]|一[个個]|那(?:一)?[班趟]|"
    r"[哪那这這](?:一)?[个個种種]|航班|[机機]票|班次|[报報][价價]|方案|[比較较]|"
    r"[这這那哪一班趟的是和也想要就先我吧啊呢它吗嗎最更又且、，。！？,?.!\s]|"
    r"\b(?:the|a|which|one|of|is|was|for|me|please|those|these|that|them|and|or|"
    r"show|only|out|my|previous|options?|flights?|fares?|itinerar(?:y|ies)|"
    r"in|its|final|all-in|total|price|cost|including|checked|baggage|bags?|choose|pick|select|go|with|compare)\b",
    re.I,
)


def existing_preference(words):
    remaining = words
    for pattern in (_REPRICE, _CHECK, _PRICE, _TIME, _DIRECT, _FLIGHT):
        remaining = pattern.sub(" ", remaining)
    return not _COMPARISON_WORDS.sub("", remaining).strip()


def asks_to_reprice(words):
    # The price and the request to check it can occur in either order.
    # Asking which fare won the comparison leaves the options unselected.
    return bool(_PICK.search(words) or _REPRICE.search(words) or (
        _CHECK.search(words) and _PRICE_LABEL.search(words) and not _WHICH.search(words)
    ))


def chat_turn(runtime, payload, principal, chat):
    if (
        not chat
        or not principal
        or principal.get("kind") != "owner"
        or payload.attachment_ids
        or chat.attachment_ids
        or payload.selected_commerce_card
        or payload.shopping_review
        or payload.flight_review
    ):
        return None
    words = payload.message
    price = bool(_PRICE.search(words))
    duration = bool(_TIME.search(words))
    if not (price or duration) or re.search(
        r"购物|購物|商品|哪款|哪件|这款|這款|退款|退票|\b(?:product|item|refund)\b", words, re.I
    ):
        return None
    if not existing_preference(words):
        return None
    service = runtime.live_flight_checkouts
    zh = payload.language == "zh" or bool(re.search(r"[\u3400-\u9fff]", words))
    rows = []
    if chat.items and chat.items[-1].get("role") == "assistant":
        with service.store.connection() as db:
            saved = db.execute(
                "SELECT result FROM assistant_replies WHERE id=?",
                (chat.items[-1].get("operation_id"),),
            ).fetchone()
        latest = json.loads(saved[0]) if saved else {}
        if (latest.get("live_scope") or {}).get("chat") == chat.id and latest.get("live_id"):
            rows = [service._get(latest["live_id"], service.owner(principal), chat.id)]
    if not rows and _FLIGHT.search(words):
        rows = service._rows(principal, chat.id)
    rows = [
        r
        for r in rows
        if r.get("active")
        and r.get("market")
        and r.get("task_id") == chat.task_id
        and r.get("approved_minor") is None
        and r["state"] in {"offers", "searching", "review", "seller_only"}
    ]
    if not rows:
        return None
    if len(rows) != 1:
        return {
            "mode": "local",
            "kind": "clarify",
            "saved": False,
            "message": (
                "请在要比较的那次航班查询里选择总价或旅程用时。"
                if zh
                else "Choose the flight search to compare."
            ),
        }
    metric = "both" if price and duration else "price" if price else "duration"
    prepared = asks_to_reprice(words)
    row = rows[0]
    view = service.action(
        principal,
        chat.id,
        row["id"],
        "fare_" + metric,
        row["version"],
        preference_pick=prepared,
        nonstop_only=bool(_DIRECT.search(words))
        and not re.search(
            r"(?:不要求|不限|不用|不必).{0,3}直[飞飛]|connections? (?:are |is )?fine", words, re.I
        ),
    )
    return comparison_reply(view, chat, zh)


def comparison_reply(view, chat, zh):
    comparison = view.get("fare_comparison") or {}
    if comparison.get("selected"):
        msg = (
            "已按你的偏好重新核对这班航班，请查看最终总价和行李。"
            if zh
            else "The selected fare was repriced. Review its final party total and baggage."
        )
    elif comparison.get("state") == "compared":
        parts = []
        for choice in comparison["choices"]:
            money = f"{choice['currency']} {choice['amount_minor'] / 100:,.2f}"
            minutes = (choice["seconds"] + 59) // 60
            criterion = (
                ("总价最低" if zh else "Lowest total")
                if choice["criterion"] == "price"
                else ("在途用时最短" if zh else "Shortest time in transit")
            )
            label = f"第 {choice['number']} 项" if zh else f"option {choice['number']}"
            parts.append(f"{criterion} · {label} · {money} · {minutes // 60}h {minutes % 60}m")
        msg = "。".join(parts) if zh else ". ".join(parts)
        if comparison.get("incomplete_routes"):
            msg += ("。部分机场没有返回报价，以上只比较已核实的选项。" if zh else
                    ". Some airports did not return fares. This comparison covers verified options only.")
    elif comparison.get("state") == "searching":
        msg = "还有机场正在返回报价。" if zh else "Additional airports are still returning quotes."
    else:
        msg = (
            "暂时没有符合这些条件且总价已核实的选项。"
            if zh
            else "There is no currently verified fare that meets those conditions."
        )
    return {
        "kind": "live_flight_checkout",
        "mode": "local",
        "saved": False,
        "conversation_id": chat.id,
        "message": msg,
        "live_flight_checkout": view,
    }
