"""Mixed voice and text choices remain attached to the offer the owner just saw."""

import asyncio
import base64
import json
import httpx
import pytest

from desk.app import COOKIE
from desk.openai_live import OPENAI_LIVE_ENDPOINT
from desk.voice import VoiceConfig
from test_shopify_catalogue import catalog, send  # noqa: F401
from voice_fixtures import Provider, Socket


def test_voice_search_and_comparison_in_the_same_caption_share_one_list(catalog):  # noqa: F811
    from desk import voice_commerce, offer_review
    from desk.text_sessions import memory_context

    client, runtime, shop, _ = catalog
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    chat = runtime.voice.conversations.open(owner, memory_context(runtime, True)[0])
    words = "帮我搜几款笔记本，顺便比比价"
    group = ("current", 5)
    chat.append_voice_fragment("user", words, *group)
    first, _ = voice_commerce.prepare(
        runtime, owner, chat, "voice/search", {"shopify_query": {"query": "notebook"}}, words, "zh",
        voice_turn=group,
    )
    offer_review.remember(chat, first, voice_turn=group)
    choice = {"offer_choice": {"action": "compare", "category": "product"}}
    follow, response = voice_commerce.prepare(
        runtime, owner, chat, "voice/compare", choice, words, "zh", voice_turn=group,
    )
    assert first["catalog_handle"] == follow["catalog_handle"]
    assert "说明要核对" not in response["spoken_summary"]
    assert len(shop.calls) == 1
    chat.append_voice_fragment("user", "换个话题", "current", 6)
    assert not offer_review.spoken_offer(chat, group)


async def spoken(runtime, owner, chat, words, calls, *, expect_review=False, rejected_review=None,
                 readback_trace=None):
    service = runtime.voice
    service.config = VoiceConfig(
        "openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fixture", "marin"
    )

    class Live(Provider):
        async def send(self, raw):
            event = json.loads(raw)
            self.sent.append(event)
            if event["type"] == "session.start":
                self.queue.put_nowait({"type": "session.started"})
            if event["type"] == "session.close":
                self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 2}})
            if readback_trace is not None:
                if event["type"] == "response.item.create":
                    readback_trace.append("tool result")
                    def drained():
                        readback_trace.append("end of earlier speech")
                        self.queue.put_nowait({"type": "session.output_audio.delta",
                                               "delta": base64.b64encode(bytes(9600)).decode()})
                    asyncio.get_running_loop().call_later(.08, drained)
                elif event["type"] == "session.instructions.append":
                    readback_trace.append("request verified price")
            if rejected_review is not None and event["type"] == "response.create":
                for kind in ("created", "completed"):
                    self.queue.put_nowait({
                        "type": "response.event", "delegation_id": "dlg",
                        "event": {"type": "response." + kind, "response": {
                            "id": "continue", "status": kind,
                            "usage": {"input_tokens": 1, "output_tokens": 1},
                        }},
                    })
            if rejected_review is not None and event["type"] == "session.instructions.append":
                self.queue.put_nowait({"type": "session.output_audio.delta", "delta": "EAE="})
                self.queue.put_nowait({"type": "session.output_transcript.delta", "delta": "五十港元。"})

    provider = Live()

    def speak():
        provider.queue.put_nowait(
            {
                "type": "session.input_transcript.delta",
                "delta": words,
                "start_ms": 100,
                "end_ms": 1200,
            }
        )

        def emit(value):
            provider.queue.put_nowait(
                {"type": "response.event", "delegation_id": "dlg", "event": value}
            )

        emit({"type": "response.created", "response": {"id": "response"}})
        for i, (name, arguments) in enumerate(calls):
            emit(
                {
                    "type": "response.function_call_arguments.done",
                    "name": name,
                    "arguments": json.dumps(arguments),
                    "call_id": f"call-{i}",
                    "response_id": "response",
                }
            )
        if readback_trace is not None:
            for packet in (bytes(9600), b"\x11\x02"):
                provider.queue.put_nowait({"type": "session.output_audio.delta",
                                           "delta": base64.b64encode(packet).decode()})
        emit(
            {
                "type": "response.completed",
                "response": {
                    "id": "response",
                    "status": "completed",
                    "usage": {"input_tokens": 1, "output_tokens": 1},
                },
            }
        )

    class Browser(Socket):
        async def send_json(self, event):
            await super().send_json(event)
            if rejected_review is not None and event["type"] == "turn_complete":
                self.queue.put_nowait({"type": "stop"})
            elif expect_review and rejected_review is None and event["type"] == "turn_review":
                self.queue.put_nowait({"type": "stop"})
            if event["type"] in {
                "site_review",
                "catalogue_review",
                "shopping_checkout",
                "flight_checkout",
                "hotel_checkout",
                "price_alert_review",
                "price_alert_status",
                "trip_plan",
                "personal_plan",
            }:
                if not expect_review and rejected_review is None:
                    self.queue.put_nowait({"type": "stop"})

    browser = Browser(when_ready=speak)
    service.connector = lambda *args, **kwargs: provider
    principal = service.consume(service.ticket(owner)["ticket"])
    await asyncio.wait_for(service.run(browser, principal, "zh", conversation_id=chat), timeout=7)
    offered = {
        tool["name"] for tool in provider.sent[0]["session"]["delegation"]["responses"]["tools"]
    }
    assert {"public_shop_search", "review_current_offer"} <= offered
    cards = [
        event
        for event in browser.messages
        if event["type"]
        in {
            "site_review",
            "catalogue_review",
            "shopping_checkout",
            "hotel_checkout",
            "flight_checkout",
            "price_alert_review",
            "price_alert_status",
            "trip_plan",
            "personal_plan",
        }
    ]
    assert len(cards) == 1, browser.messages
    if rejected_review is not None:
        rejected_review.extend(browser.messages)
    if expect_review:
        assert [e["turn_id"] for e in browser.messages if e["type"] == "turn_review"] == [1]
        assert next(i for i, e in enumerate(browser.messages) if e["type"] == "turn_review") > browser.messages.index(cards[0])
    intake = next(
        event
        for event in browser.messages
        if event["type"] == "transcript" and event.get("role") == "user"
    )
    assert cards[0]["caption_group"] == intake["caption_group"]
    return cards[0]


def test_voice_uses_real_catalogue_then_rechecks_the_same_selection(catalog):  # noqa: F811
    client, runtime, shop, _ = catalog
    runtime.shop_orders.enabled = True
    runtime.shop_orders.shopify_only = False  # Keep both catalogs available for this routing test.
    shop.shirts()
    shop.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "XL"}]
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    result = asyncio.run(
        spoken(
            runtime,
            owner,
            None,
            "我要两件纯白 XL 的 T 恤",
            [
                ("sandbox_shop_search", {}),
                (
                    "public_shop_search",
                    {
                        "query": "plain cotton T-shirt",
                        "quantity": 2,
                        "color": "White",
                        "size": "XL",
                    },
                ),
            ],
        )
    )
    assert result["type"] == "catalogue_review"
    assert result["catalog_handle"]["query"]["quantity"] == 2
    chat = result["conversation_id"]
    with runtime.store.connection() as db:
        assert (
            db.execute(
                "SELECT outcome FROM tool_calls WHERE tool='sandbox_shop_search'"
            ).fetchone()[0]
            == "SHOP_USE_CATALOGUE"
        )
        assert not db.execute("SELECT COUNT(*) FROM sandbox_shop_orders").fetchone()[0]
    # Reuse the current catalogue even when a delegate mistakenly requests a flight review.
    follow = asyncio.run(
        spoken(runtime, owner, chat, "嗯选第一个吧", [("flight_purchase_review", {})])
    )
    assert follow["catalog_handle"] == result["catalog_handle"]
    chosen = send(client, "typed-same-list", "比较一下", conversation_id=chat)
    chosen.raise_for_status()
    assert chosen.json()["catalog_handle"] == result["catalog_handle"]
    assert [call[0] for call in shop.calls] == ["search_catalog", "get_product"]
    assert not runtime.live_flight_checkouts._rows(owner, chat)
    assert "checkout_url" not in json.dumps(follow)


@pytest.mark.parametrize("call", ["repeat_number", "same_search", "conflict", "new_quantity", "test_first"])
def test_spoken_switch_to_shopify_test_uses_the_checked_offer(catalog, call):  # noqa: F811
    from desk.shopify_development import DevStore
    from test_shopify_development import ACCOUNT, Shopify
    from test_shopify_catalogue import original

    client, runtime, shop, _ = catalog
    runtime.shop_orders.shopify_only = True
    test_store = Shopify()
    runtime.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(test_store.handle))
    principal = {"kind": "owner", "session": client.cookies[COOKIE]}
    shop.shirts()
    shop.options = [{"name": "Color", "label": "White"}, {"name": "Size", "label": "XL"}]
    query = {"query": "plain short sleeve T-shirt", "quantity": 1, "country": "HK",
             "currency": "HKD", "color": "Pure White", "size": "XL"}
    if call == "test_first":
        query["test_checkout"] = True
    result, path, scope = original(client, query)
    chat = scope["conversation_id"]
    if call != "test_first":
        assert client.get(path + "/choices/1", params=scope).json()["guest_checkout_available"]
    if call == "test_first":
        tool = ("review_current_offer", {"action": "inspect", "category": "product", "number": 1})
    elif call in {"same_search", "new_quantity"}:
        tool = ("public_shop_search", {**query, "test_checkout": True,
                                      "quantity": 2 if call == "new_quantity" else 1})
    else:
        tool = ("review_current_offer", {"action": "test_checkout", "category": "product",
                                         "number": 2 if call == "conflict" else 1})
    words = "选第一款吧" if call == "test_first" else "那就用测试卡,帮我模拟付款吧"
    follow = asyncio.run(spoken(runtime, principal, chat, words, [tool],
                                expect_review=call in {"repeat_number", "same_search", "test_first"}))
    handle = follow["catalog_handle"]
    assert handle["query"]["test_checkout"] is True and not test_store.writes
    if call == "new_quantity":
        assert handle["token"] != result["catalog_handle"]["token"]
        assert handle["query"]["quantity"] == 2 and not handle.get("show_test")
        return
    assert handle["token"] == result["catalog_handle"]["token"]
    view = client.get(path, params=scope).json()
    assert [op for op, args in shop.calls] == ["search_catalog", "get_product"]
    if call == "conflict":
        assert not view.get("checked_offer") and not handle.get("show_test")
    else:
        assert handle["show_test"] is True and view["checked_offer"]["number"] == 1
        assert "checkout_url" not in view["checked_offer"]
    with runtime.store.connection() as db:
        assert not db.execute("SELECT count(*) FROM shopify_test_checkouts").fetchone()[0]
        assert not db.execute("SELECT count(*) FROM tool_calls WHERE outcome='TOOL_ARGUMENTS_INVALID'").fetchone()[0]


def test_only_product_test_review_can_repeat_a_displayed_number():
    from desk.offer_review import OfferChoice

    assert OfferChoice(category="product", action="test_checkout", number=1).number == 1
    for source, action in [("flight", "test_checkout"), ("hotel", "test_checkout"),
                           ("product", "more"), ("product", "compare")]:
        with pytest.raises(ValueError):
            OfferChoice(category=source, action=action, number=1)
    with pytest.raises(ValueError):
        OfferChoice(category="product", action="inspect")


def test_voice_switches_only_the_previous_stay_then_reopens_without_searching(
    tmp_path, monkeypatch
):
    from test_nuitee_hotel_rates import QUERY, start, catalogue, rates

    client, runtime, _ = start(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    requests = []

    def lookup(request):
        assert request.headers["x-api-key"].startswith("sand_")
        requests.append(request.method)
        if request.method == "GET":
            assert request.url.params["hotelName"] == "Fixture Harbour"
            return catalogue(request)
        assert json.loads(request.content)["checkout"] == QUERY["checkout"]
        body = rates(1200).json()
        body["data"][0]["roomTypes"][0]["offerId"] = "hotel-one"
        return httpx.Response(200, json=body)

    runtime.hotel_rates.transport = httpx.MockTransport(lookup)
    actual = asyncio.run(
        spoken(
            runtime,
            owner,
            None,
            "香港的 Fixture Harbour 酒店，查实际房价",
            [
                (
                    "hotel_rate_search",
                    {**QUERY, "hotel_name": "Fixture Harbour", "environment": "production"},
                ),
            ],
        )
    )
    assert actual["rate_issue"] == "HOTEL_PRODUCTION_KEY_REQUIRED" and not requests
    assert "实时房价还没接通" in actual["message"] and "生产密钥" not in actual["message"]
    chat = actual["conversation_id"]
    # A delegate picking the flight tool cannot change a hotel request.
    tested = asyncio.run(
        spoken(runtime, owner, chat, "那就走一遍测试", [("flight_purchase_review", {})])
    )
    assert tested["type"] == "hotel_checkout" and tested["hotel_checkout"]["state"] == "offers"
    follow = send(client, "same-stay", "用测试卡", conversation_id=chat)
    follow.raise_for_status()
    assert follow.json()["hotel_checkout"]["id"] == tested["hotel_checkout"]["id"]
    assert requests == ["GET", "POST"] and not runtime.live_flight_checkouts._rows(owner, chat)


@pytest.mark.parametrize("bad_readback,with_tail", [(False, False), (True, False), (False, True)])
def test_missing_checked_baggage_in_tool_arguments_uses_only_current_voice_evidence(
    tmp_path, monkeypatch, bad_readback, with_tail,
):
    from test_nuitee_travel_mode import AgencyAir, AgencyTestCard, Merchant, opened
    from test_nuitee_card import QUERY

    client, runtime = opened(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    service = runtime.live_flight_checkouts
    air, merchant = AgencyAir(), Merchant()
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.nuitee.transport = httpx.MockTransport(air.handle)
    service.agency_card = AgencyTestCard(merchant)
    first = asyncio.run(spoken(
        runtime, owner, None, "想演练买机票，香港飞北京首都，一个人，单程，要托运二十公斤的行李。",
        [("live_flight_search", {**QUERY, "environment": "sandbox", "checked_bag_kg": 0})],
    ))
    card = first["live_flight_checkout"]
    assert card["market"]["checked_bag_kg"] == 20 and card["choices"][0]["checked_bag_kg"] >= 20
    from desk.voice_commerce import expects_flight_read
    current = runtime.voice.conversations.entries[first["conversation_id"]]
    for phrase in ("选第一个吧", "嗯,选第一个吧,帮我核对总价"):
        assert expects_flight_read(current, phrase, ("next", 1))
    assert not expects_flight_read(current, "今天天气好吗", ("next", 1))
    received = [] if bad_readback else None
    trace = [] if with_tail else None
    if bad_readback:
        monkeypatch.setattr(runtime.voice.settings, "review_notice_audio", lambda *args: b"notice" * 3000)
    second = asyncio.run(spoken(
        runtime, owner, first["conversation_id"], "嗯，选第一个吧，帮我核对总价",
        [("review_current_offer", {"category": "flight", "action": "inspect", "number": 1})],
        rejected_review=received, readback_trace=trace, expect_review=with_tail,
    ))
    if with_tail:
        assert trace == ["tool result", "end of earlier speech", "request verified price"]
    if bad_readback:
        packets = [base64.b64decode(e["audio"]) for e in received if e["type"] == "audio"]
        assert packets == [b"notice" * 3000]
        assert any("金额未播报" in e.get("text", "") for e in received)
        assert not any("五十港元" in e.get("text", "") for e in received)
    verified = second["live_flight_checkout"]
    assert verified["id"] == card["id"] and verified["selected"] == 1
    assert "HK$1,200.00" in second["message"] and "尚未付款" in second["message"]
    assert verified["state"] == "review" and verified["market"]["checked_bag_kg"] == 20
    assert not merchant.writes and not air.orders


def test_spoken_flight_comparison_reuses_same_trip_before_text_selection(tmp_path, monkeypatch):
    from test_nuitee_travel_mode import AgencyAir, AgencyTestCard, Merchant, opened
    from test_nuitee_card import QUERY

    client, runtime = opened(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    service = runtime.live_flight_checkouts
    air, merchant = AgencyAir(), Merchant()
    service.nuitee.keys = {"private": "sand_" + "s" * 22, "public": "pk_test_" + "p" * 22}
    service.nuitee.transport = httpx.MockTransport(air.handle)
    service.agency_card = AgencyTestCard(merchant)
    first = asyncio.run(
        spoken(
            runtime,
            owner,
            None,
            "帮我查测试机票，香港飞北京首都",
            [
                ("live_flight_search", QUERY),
            ],
        )
    )
    chat = first["conversation_id"]
    result = asyncio.run(
        spoken(
            runtime,
            owner,
            chat,
            "这几班差多少钱，路上要多久？",
            [
                ("review_current_offer", {"category": "flight", "action": "compare"}),
            ],
        )
    )
    initial = first["live_flight_checkout"]
    comparison = result["live_flight_checkout"]
    assert (
        comparison["id"] == initial["id"] and comparison["fare_comparison"]["state"] == "compared"
    )
    checked = send(client, "pick", "嗯选第一个吧", conversation_id=chat).json()[
        "live_flight_checkout"
    ]
    assert (
        checked["id"] == initial["id"] and checked["selected"] == 1 and checked["state"] == "review"
    )
    assert not merchant.writes and not air.orders
