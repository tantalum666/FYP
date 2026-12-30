"""Convert one selected public item into a separate, explicitly simulated order."""

from dataclasses import dataclass
import re

from ..calendar import iso
from ..hkd import read_count
from ..store import DomainError
from .marketplace import MARKETPLACES, TEST_STORE, Listing
from .request import SITES
from .zinc_test import test_quote


@dataclass(frozen=True)
class Edit:
    number: int | None
    units: int | None
    by_owner: bool = False


def change(words):
    """Recognize only a whole correction to the numbered list. Mixed topics go to the model."""
    text = re.sub(r"\s+", "", words)
    text = re.sub(r"^(?:我)?(?:[还還]是|[干乾]脆|决定|決定)(?=(?:[换換改选選要买買]|第))", "", text)
    intent = re.fullmatch(
        r"(?P<choice>[^,]{0,24}?),?(?:最[后後]|付款的[时時]候)?(?:我(?:想|要)?(?:自己|[亲親]自)|本人|由我)(?:来|來|去)?(?:原站|[网網]站)?(?:[结結][账帳賬]|付款|支付|付[钱錢]?|下[单單])(?:吧|就好)?"
        r"|(?:i'll|iwill|letme)(?:checkout|pay)(?:myself|atthestore)?",
        text,
    )
    if intent:
        text = intent["choice"] or ""
        if not text:
            return Edit(None, None, True)
    value = r"[1-9一二三四五六七八九十两兩][0-9一二三四五六七八九十]?"
    pick = rf"(?:(?:不要[这這][个個],?)?(?:我想|那就|就|先)?(?:[帮幫]我)?(?:[选選买買拿用要]|[换換]成?|改成?|改[为為])?第(?P<n>{value})[个個款件项項]?)"
    count = rf"(?:(?:把)?(?:[数數]量)?(?:我想|我要|只|要|[买買]|改成?|改[为為]|[换換]成?|[设設][为為]|是){{0,2}}(?P<q>{value})[件个個支只条條台套本部双雙盒包])"
    tail = r"(?:,?(?:用)?(?:[测測][试試]卡?|模[拟擬]|演[练練])(?:付款|下[单單]|[购購][买買])?)?(?:吧|就好)?"
    m = re.fullmatch(rf"(?:{pick})?,?(?:{count})?{tail}", text)
    if m and (m["n"] or m["q"]):
        return Edit(
            read_count(m["n"]) if m["n"] else None,
            read_count(m["q"]) if m["q"] else None,
            bool(intent),
        )
    m = re.fullmatch(
        rf"(?:把)?[数數]量(?:改成?|[设設]为|是)?({value})|(?:change (?:the )?quantity to|make it) ([1-9][0-9]?)",
        words,
    )
    if m:
        return Edit(None, read_count(m[1] or m[2]))
    return None


def prevent_duplicate(db, row):
    """The read and the new claim must share the same SQLite write transaction."""
    item = Listing.from_offer(row["selected"])
    prior = db.execute(
        """SELECT 1 FROM site_offer_reviews WHERE id<>?
        AND json_extract(data,'$.source')='market_test'
        AND json_extract(data,'$.state') IN ('checking','unverified')
        AND json_extract(data,'$.reference') IS NOT NULL
        AND json_extract(data,'$.epoch')=?
        AND json_extract(data,'$.selected.site')=?
        AND json_extract(data,'$.selected.market')=?
        AND json_extract(data,'$.selected.item_code')=? LIMIT 1""",
        (row["id"], row["epoch"], item.site, item.market, item.code),
    ).fetchone()
    if prior:
        raise DomainError("SITE_CHECK_ORIGINAL", 409)


def amend(service, principal, chat, view, edit):
    """Change quantities in the original list or replace an unsubmitted selection atomically."""
    with service.lock:
        row = service._get(view["id"], service.owner(principal), chat.id)
        check(row["version"] == view["version"] and row["state"] in {"review", "offers"})
        live = service.links.get(row["id"])
        if (
            not live
            or (edit.number and edit.number > len(live["offers"]))
            or (edit.units is not None and not 1 <= edit.units <= 20)
        ):
            # Never leave an old review open under a rejected new choice.
            service.supersede(principal, chat, ident=row["id"])
            return service.view(principal, chat.id, row["id"])
        if row["source"] == TEST_STORE:
            index = edit.number or row["review_number"]
            old = Listing.from_offer(row["selected"])
            item = Listing.from_offer(live["offers"][index - 1])
            check((old.site, old.market) == (item.site, item.market))
            if row["binding"] is not None:
                check(row["binding"] == service.providers[TEST_STORE].binding())
            units = edit.units or row["selected"]["units"]
            if units > (live["offers"][index - 1].get("listed_units") or 20):
                service.supersede(principal, chat, ident=row["id"])
                return dict(service.view(principal, chat.id, row["id"]), issue="insufficient")
            row.update(
                review_number=index,
                selected=test_quote(item, units, live["query"]),
                query={"quantity": units},
            )
        else:
            check(row["source"] in MARKETPLACES)
            units = edit.units
        row["version"] += 1
        with service.store.connection(write=True) as db:
            service._same_scope(db, principal, row)
            check(row["expires"] > iso(service.store.clock()))
            service._write_row(db, row)
        if units:
            live["query"]["quantity"] = units
            live["unit_only"] = False
            for item in live["offers"]:
                if item.get("unit_minor"):
                    item["total_minor"] = (
                        item["unit_minor"] * units
                        if units <= (item.get("listed_units") or 20)
                        else None
                    )
        return service._view(row)


def check(ok):
    if not ok:
        raise DomainError("SITE_REVIEW_CHANGED", 409)


def option_for(row, view, decision):
    """Validate both owner and test handoffs against the exact public offer."""
    check(
        row["source"] in MARKETPLACES and view["state"] == "offers" and not view.get("native_test")
    )
    check(not decision.confirm_demo and decision.currency is None and decision.total_minor is None)
    check(decision.number and decision.number <= len(view["offers"]))
    option = view["offers"][decision.number - 1]
    item = Listing.from_offer(option)
    check(
        item.site == row["source"] and item.url == option["url"] and decision.item == item.identity
    )
    units = decision.units
    check(units and (view.get("unit_only") or units == view["query"]["quantity"]))
    check(units <= (option.get("listed_units") or 20))
    return item, option, units


def rehearsal(service, row, item, option, number, units, query):
    """The same test options apply before and after an untouched store selection."""
    provider = service.providers[TEST_STORE]
    binding = provider.binding() if provider.available() else None
    if not binding:
        from .trial_checkout import offer as card_offer

        listing = dict(option)
        if listing.get("unit_minor"):
            listing["total_minor"] = listing["unit_minor"] * units
        if not card_offer(service, {"state": "review"}, listing):
            return None
    return {
        **{k: row[k] for k in ("id", "task_id", "epoch", "expires", "_serial")},
        "source": TEST_STORE,
        "selected": test_quote(item, units, query),
        "binding": binding,
        "query": {"quantity": units},
        "version": row["version"] + 1,
        "state": "review",
        "review_number": number,
    }


def start(service, principal, row, decision):
    """Select from the exact list kept by the service. No arbitrary client or model URL."""
    with service.lock:
        view = service._view(row)
        item, option, units = option_for(row, view, decision)
        row = rehearsal(service, row, item, option, decision.number, units, view["query"])
        if row is None:
            raise DomainError("SITE_DEMO_DISABLED", 409)
        with service.store.connection(write=True) as db:
            service._same_scope(db, principal, row)
            check(row["expires"] > iso(service.store.clock()))
            service._write_row(db, row)
        return service._view(row)


def display(service, row, visible):
    offer = row["selected"]
    item = Listing.from_offer(offer)
    visible.update(
        demo=True,
        kind="product",
        label=SITES[item.site][0],
        selected=offer,
        market_test=True,
        can_simulate=bool(row.get("binding")),
        query={"quantity": offer["units"]},
        item_url=item.url,
    )
    if row["state"] == "superseded":
        return dict(visible, state="expired", issue="replaced")
    if row["state"] == "review" and row["expires"] <= iso(service.store.clock()):
        return dict(visible, state="expired")
    if row.get("issue"):
        visible["issue"] = row["issue"]
    if proof := row.get("receipt"):
        visible["receipt"] = {k: v for k, v in proof.items() if k != "merchant_ref"}
    original = service.links.get(row["id"])
    if original and 1 <= row["review_number"] <= len(original["offers"]):
        source = original["offers"][row["review_number"] - 1]
        if source.get("url") == item.url:
            # The quantity picker may replace the single-item reference on the list.
            visible["listing"] = dict(source)
            if source.get("unit_minor") is not None:
                visible["listing"]["total_minor"] = source["unit_minor"] * offer["units"]
            from .trial_checkout import offer as card_offer

            if trial := card_offer(service, row, visible["listing"]):
                visible["trial_offer"] = dict(trial, task_id=row.get("task_id"))
    return visible


def approve(row, decision):
    item = Listing.from_offer(row["selected"])
    check(decision.item == item.identity and decision.units == row["selected"]["units"])
    check(decision.confirm_demo and decision.action == "confirm")


def summary(view, zh):
    if view.get("market_test"):
        proof = view.get("receipt")
        if proof:
            if proof.get("phase") == "failed":
                return (
                    "测试订单未完成，未向商城下单。"
                    if zh
                    else "The test did not complete. No marketplace order."
                )
            if proof.get("paid"):
                return (
                    "已在 Zinc 核对模拟订单和模拟扣款。原商城没有订单。"
                    if zh
                    else "Verified the Zinc test order and simulated payment. No marketplace order."
                )
            return (
                "已查到 Zinc 模拟订单，测试卡只有预授权，没有真实消费。"
                if zh
                else "Zinc test order verified. Test authorization only. No real charge."
            )
        if view["state"] == "review":
            if view.get("trial_offer"):
                return (
                    "请核对商品和数量。可以按参考小计用 Stripe 试付，不会真实购买。"
                    if zh
                    else "Check the item and quantity. You can try a Stripe sandbox payment for the subtotal. No real purchase."
                )
            if not view.get("can_simulate"):
                return (
                    "这项商品目前无法试付。没有提交订单。"
                    if zh
                    else "Test checkout is unavailable for this item. No order was placed."
                )
            return (
                "这是 Zinc 模拟订单。请核对商品、数量和测试金额，确认后才会提交。"
                if zh
                else "Review the item, quantity and test amount. Only your confirmation submits to Zinc's sandbox."
            )
        return (
            "测试结果待核实，请只查原单。"
            if zh
            else "Test result pending. Check the original order only."
        )
    count = len(view.get("offers", []))
    if not count:
        return None
    label = view["label"]
    if view.get("native_test"):
        return (
            "这是 eBay 官方沙盒商品。请在 eBay 测试页核对配送、税费和付款选项。尚未提交。"
            if zh
            else "This is an eBay Sandbox listing. Review shipping, tax and payment options on eBay's test page. Nothing submitted."
        )
    if view.get("test_requested") and not view.get("can_rehearse"):
        return (
            "这张卡暂时无法试付，未提交任何订单。"
            if zh
            else "A test checkout is unavailable for this card. No order was placed."
        )
    if view.get("focus"):
        if view.get("unit_only") and view.get("test_requested"):
            return (
                f"已选 {label} 的第 {view['focus']} 项。想演练买几件？"
                if zh
                else f"Selected option {view['focus']} on {label}. How many should I use for the simulation?"
            )
        return (
            f"已选 {label} 的第 {view['focus']} 项。请在原站核对，尚未下单。"
            if zh
            else f"Selected option {view['focus']} from {label}. Check the seller's page. No order yet."
        )
    if view.get("test_requested"):
        return (
            f"{label} 有 {count} 个候选。选一项核对测试订单，不会真实购买。"
            if zh
            else f"{count} items on {label}. Choose one to review a test order. No real purchase."
        )
    return (
        f"找到 {count} 个 {label} 商品链接。请到原站核对规格和最终价格，没有下单。"
        if zh
        else f"Found {count} {label} links. Check the options and total with the seller. Nothing ordered."
    )
