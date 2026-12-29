"""Public trip cards and spoken summaries. Do not serialize supplier credentials or calendar events."""

from .places import locate


def money(minor):
    return f"HK${minor / 100:,.2f}"


def say(message, *, clarify=False):
    return {
        "mode": "local",
        "kind": "clarify" if clarify else "reply",
        "message": message,
        "saved": False,
    }


def problem(code, zh):
    messages = {
        "withdrawn": (
            "好，这次不查日历和机酒。",
            "I’ll leave your calendar and travel inventory untouched.",
        ),
        "currency": (
            "机酒合计目前按港币比较。你的总预算折合多少港币？",
            "I compare totals in HKD. What total budget should I use in HKD?",
        ),
        "destination": (
            "想去哪座城市？我可以一起比较有空的日期、往返航班和住宿。",
            "Which city should I check for flights and a stay?",
        ),
        "origin": (
            "从哪座城市或机场出发？我会接着查日历、往返航班和酒店。",
            "Where will you fly from? I’ll check the calendar, return flights and hotels.",
        ),
        "unsupported": (
            "还没核实这个城市的往返机场。换个城市名或给我机场代码试试。",
            "I couldn't verify the airports for that city. Try its city name or an airport code.",
        ),
        "same": (
            "出发地和目的地相同。想从哪里飞，或者只查本地酒店？",
            "The airports match. Where are you flying from, or do you only need a hotel?",
        ),
        "expired": (
            "这份方案已过期或不属于当前对话。请重新查价，我不会用旧报价预订。",
            "This plan has expired or belongs to another conversation. I need a fresh search.",
        ),
        "dates": (
            "这组日期不适合往返。请给一个未来的出发日期和 1 到 21 晚的住宿时长。",
            "Please give a future departure date and a stay of one to 21 nights.",
        ),
        "scope": (
            "登录、日历授权或隐私设置已变化，这次结果已作废。",
            "The sign-in, calendar access or privacy settings changed. These results are no longer current.",
        ),
        "number": (
            "这份方案里没有这个选项。选一个卡片上显示的编号即可。",
            "That option is not on this plan. Choose a displayed number.",
        ),
        "party": (
            "现在只能对比一间房、最多两位成人的往返组合，不能按成人价格代替儿童报价。",
            "I can compare one room for up to two adults here. I can't substitute adult prices for children.",
        ),
        "no_handoff": (
            "这项报价只供规划参考，当前无法打开对应的预订复核。没有订票或订房。",
            "This planning quote cannot open a booking review. Nothing has been booked.",
        ),
        "calendar": (
            "无法完整读取日历，暂时不能确认这份行程。说「再试一次」就能按原条件核对。",
            "I couldn't read the full calendar. Say “try again” to recheck the same trip.",
        ),
        "changed": (
            "日历刚有变化，原方案可能有冲突。请重新规划，没有订票或订房。",
            "The calendar changed. Replan before using this option. Nothing has been booked.",
        ),
        "busy": (
            "还有旅行查询在进行，稍后再试。",
            "A trip search is still running. Please try again shortly.",
        ),
    }
    return say(messages[code][0 if zh else 1], clarify=True)


def reason(best, choices, zh):
    cheapest = min((pair[0] for pair in choices), key=lambda t: t.total)
    if best.total > cheapest.total:
        gain = (best.free - cheapest.free) / 60
        fewer = cheapest.stops - best.stops
        extra = money(best.total - cheapest.total)
        if fewer > 0 or gain >= 0.5:
            facts = []
            if fewer > 0:
                facts.append(f"少中转 {fewer} 次" if zh else f"{fewer} fewer connections")
            if gain >= 0.5:
                facts.append(
                    f"多约 {gain:.1f} 小时游玩" if zh else f"about {gain:.1f} more hours in town"
                )
            return (
                f"比最低价多 {extra}，" + "，".join(facts) + "。"
                if zh
                else f"{extra} above the lowest price for " + " and ".join(facts) + "."
            )
        if (
            best.hotel_score > cheapest.hotel_score
            and best.hotel["hotel"] != cheapest.hotel["hotel"]
        ):
            return (
                f"比最低价多 {extra}，住宿位置、评价和退款条件的综合表现更好。"
                if zh
                else f"{extra} above the lowest price for a better balance of location, guest feedback and refund terms."
            )
        return "兼顾航班时段和住宿条件。" if zh else "Balances flight timing and the stay."
    return (
        "这是符合条件的组合里最低的机酒小计。"
        if zh
        else "This has the lowest flight and hotel subtotal among matching options."
    )


def present(plan, zh):
    q, stats, choices = plan.query, plan.stats, plan.options
    dest = locate(q.destination)[0].label(zh)
    mode = q.environment
    selected = plan.selected
    stale_calendar = plan.google in {"unavailable", "reconnect"}
    label = (
        ("Nuitée 沙盒试算" if zh else "Nuitée sandbox estimate")
        if mode == "sandbox"
        else ("Nuitée 查询报价" if zh else "Nuitée search estimate")
    )
    checked = (
        ("桌面和 Google 主日历" if zh else "desktop and primary Google calendars")
        if plan.google == "checked"
        else ("桌面日历" if zh else "desktop calendar")
    )
    if getattr(plan, "shared_calendar", False):
        checked = ((" Alice 服务日历和 Google 主日历" if zh else "Alice and primary Google calendars")
                   if plan.google == "checked" else (" Alice 服务日历" if zh else "Alice service calendar"))
    subject = f"已查{checked}" if zh else f"Checked the {checked}"
    if plan.google == "reconnect":
        subject += (
            "，Google 日历授权已失效，需在「连接」中重新登录"
            if zh
            else ". Reconnect Google Calendar in Connections"
        )
    elif stale_calendar:
        subject += "，Google 日历核对失败" if zh else ". Google Calendar could not be checked"
    issues = sorted(plan.faults)
    message = ""
    if choices:
        i = selected or 1
        best = choices[i - 1][0]
        start, end = best.batch.window.start, best.batch.window.end
        total = money(best.total)
        when = (
            f"{start.month}月{start.day}日到{end.month}月{end.day}日"
            if zh
            else f"{start:%d %b}–{end:%d %b}"
        )
        prefix = (
            (f"第 {i} 套" if zh else f"Option {i}")
            if selected
            else (
                ("暂可参考" if zh else "Provisional")
                if stale_calendar
                else ("我会选" if zh else "My pick is")
            )
        )
        route = (
            ("往返直飞" if zh else "nonstop both ways")
            if not best.stops
            else (f"往返共中转 {best.stops} 次" if zh else f"{best.stops} connections in total")
        )
        if not selected and best.free < best.travel and not stale_calendar:
            prefix = (
                "行程会很赶，按你的条件可选"
                if zh
                else "This would be a short stay for the flight time. One option is"
            )
        message = (
            f"{subject}。{prefix} {when}去{dest}，{route}，住{q.nights}晚。{label}，机酒合计 {total}。"
            if zh
            else f"{subject}. {prefix} {when} in {dest}, {route}, {q.nights} nights. {label} {total}."
        )
        if "alternative" in plan.assumptions:
            message = (
                f"原定 {q.departure.month} 月 {q.departure.day} 日出发会撞期，以下是之后的备选。"
                if zh
                else f"The original {q.departure:%d %b} trip conflicts. These are later alternatives. "
            ) + message
        elif "date_change" in plan.assumptions and not selected:
            message = (
                "新方案的日期也变了。"
                if zh
                else "The new recommendation changes the travel dates. "
            ) + message
        elif "around_weekend" in plan.assumptions and best.weekdays:
            message += (
                f"算到落地当天，涉及 {best.weekdays} 个平日。"
                if zh
                else f" This touches {best.weekdays} weekdays including arrival home."
            )
        elif "shorter" in plan.assumptions:
            message = (
                "按你的空档和时间要求，先看短途安排。"
                if zh
                else "A shorter stay fits better around your schedule. "
            ) + message
        if not selected:
            message += (" " if not zh else "") + reason(best, choices, zh)
        if best.free < best.travel:
            message += (
                f"两程交通约 {best.travel / 60:.1f} 小时，可玩约 {best.free / 60:.1f} 小时。"
                if zh
                else f" About {best.travel / 60:.1f} hours flying and connecting, {best.free / 60:.1f} hours in town."
            )
        if issues:
            message += (
                "部分查询未完成，仅比较已返回的组合。" if zh else " Some searches were incomplete."
            )
        if selected:
            message += "尚未预订或付款。" if zh else " Nothing booked or paid."
        home_date, home_time = best.fare["inbound"][-1]["arrives"][:16].split("T")
        if home_date != end.isoformat():
            message += (
                f"注意回程在 {int(home_date[5:7])} 月 {int(home_date[8:10])} 日 {home_time} 落地。"
                if zh
                else f" Return lands on {home_date} at {home_time}."
            )
    else:
        missing = {
            "expired": (
                "报价已过期，可以按原条件重新查询。",
                "The prices expired. Recheck using the original criteria.",
            ),
            "production": (
                "目前没有可用的生产机酒报价。可以明确说「用沙盒演练」。",
                "Live flight and hotel access is unavailable. Ask for a sandbox plan to rehearse.",
            ),
            "sandbox": (
                "本机尚未接通完整的 Nuitée 测试库存，无法核实机酒组合。",
                "The Nuitée sandbox is not fully connected here.",
            ),
            "nationality": (
                "查真实住宿报价还需要旅客国籍。",
                "Which guest nationality should I use for the live hotel quote?",
            ),
            "dates": (
                "所选日期和日历安排有冲突，需要换个时间。",
                "Your calendar conflicts with those dates. Try another week.",
            ),
            "weekdays": (
                "没有符合平日天数限制的空档，可以缩短住宿或换一周。",
                "No clear dates match the weekday limit. A shorter stay or a different week could work.",
            ),
            "no_flight": (
                "暂时没拿到匹配的往返报价。",
                "No matching round-trip fare was returned.",
            ),
            "no_hotel": (
                "暂时没拿到同一日期的房价。",
                "No stay price was returned for those dates.",
            ),
            "conditions": (
                "在行李、直飞或起降时段限制下，没有符合住宿日期的航班。",
                "No flights met the dates, baggage, timing and stop requirements.",
            ),
            "failed": (
                "部分供应商查询失败，没法核实完整机酒总价。",
                "A supplier check failed. I could not verify a combined price.",
            ),
        }
        if plan.problem == "budget":
            low = money(stats["lowest_minor"])
            gap = money(stats["lowest_minor"] - q.budget_hkd * 100)
            detail = (
                f"这批最低机酒小计 {low}，超过你的总预算 {gap}。可以换日期或缩短住宿。"
                if zh
                else f"The lowest subtotal, {low}, exceeds your budget by {gap}. Different dates or a shorter stay could help."
            )
        elif plan.problem == "weekdays" and q.max_weekdays == 0 and q.nights > 1:
            detail = (
                f"只用周六、周日最多住一晚，放不下 {q.nights} 晚。要缩短为一晚，还是把周五或周一也算上？"
                if zh
                else f"A strict Saturday–Sunday trip fits one night. Shorten the {q.nights}-night stay or include weekdays?"
            )
        elif tip := stats.get("tradeoff"):
            total = money(tip["total_minor"])
            at = tip["arrival"].replace("T", " ")
            if tip["condition"] == "nonstop":
                detail = (
                    f"这批直飞没有合适的。若接受往返共中转 {tip['stops']} 次，机酒可到 {total}，其他条件不变。要看看吗？"
                    if zh
                    else f"No nonstop trip fits. Allowing {tip['stops']} connections in total would give a {total} option. Want to see it?"
                )
            else:
                condition = (
                    ("晚些落地" if tip["condition"] == "return_by" else "接受红眼航班")
                    if zh
                    else (
                        "a later arrival"
                        if tip["condition"] == "return_by"
                        else "overnight flights"
                    )
                )
                detail = (
                    f"起降时间卡住了。如果可以{condition}，有一套机酒 {total}，回程 {at} 落地。要看看吗？"
                    if zh
                    else f"The times rule out these flights. Allowing {condition} gives a {total} trip landing at {at}. Want to see it?"
                )
        else:
            detail = missing[plan.problem][0 if zh else 1]
        message = f"{subject}。{detail}" if zh else f"{subject}. {detail}"
        if mode == "sandbox":
            message = label + ("。" if zh else ". ") + message
    card = {
        "id": plan.id,
        "city": dest,
        "origin": plan.origin,
        "airports": list(plan.destinations),
        "environment": mode,
        "google": plan.google,
        "checked_at": plan.checked_at,
        "expires_at": plan.expires_at,
        "assumptions": sorted(plan.assumptions),
        "nights": q.nights,
        "adults": q.adults,
        "checked_bag_kg": q.checked_bag_kg,
        "avoid_red_eye": bool(q.avoid_red_eye),
        "max_weekdays": q.max_weekdays,
        "return_by": q.return_by,
        "budget_hkd": q.budget_hkd,
        "preference": q.preference,
        "hotel_brand": q.hotel_brand,
        "pace": q.pace,
        "refundable": q.refundable,
        "nonstop": q.nonstop,
        "area": q.area,
        "problem": plan.problem,
        "faults": issues,
        "stats": stats,
        "periods": [[str(a), str(b)] for a, b in plan.windows],
        "selected": selected,
        "watch_target": plan.watch_target,
        "focused": plan.focused,
        "options": [trip.view(i + 1, tag) for i, (trip, tag) in enumerate(choices)],
    }
    return {**say(message), "kind": "trip_plan", "trip_plan": card}
