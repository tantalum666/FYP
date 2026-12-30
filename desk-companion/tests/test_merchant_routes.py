"""Check the actual tool set sent to an isolated owner Session, not just prompt text."""

import pytest
from urllib.parse import urlsplit, parse_qs

from desk.merchant_sites import routing
from desk.merchant_sites.request import SiteQuery, explicit_site, route
from test_nuitee_hotel_rates import start, send


@pytest.mark.parametrize(
    "text,expected",
    [
        ("帮我在淘宝买两件白色 XL T 恤", "taobao"),
        ("在京东买个 U 盘，容量要 128GB", "jd"),
        ("不走 Shopify，去 Amazon 买鼠标", "amazon"),
        ("改在 eBay 上买吧", "ebay"),
        ("在 Lazada 找一个 USB flash drive", "lazada"),
        ("不要用淘宝，改在天猫买", "tmall"),
        ("買兩件衣服，去蝦皮", "shopee"),
        ("不用 Shopify，在别的网站买个水杯", "retail"),
        ("除了 Shopify 还有其他网站可以买 T 恤吗？", "retail"),
        ("订个酒店，帮我用 Booking.com 查广州四季", "booking"),
        ("不用 Nuitée，换 Agoda 查大阪的酒店", "agoda"),
        ("帮我在 Trip.com 订房", "trip"),
        ("这次去东京，酒店从携程订", "trip"),
        ("用别的平台订酒店吧", "trivago"),
        ("Book a hotel in Seoul on another website", "trivago"),
        ("Try the WooCommerce test shop", "woo"),
        ("帮我试下 Mews 演示酒店", "mews"),
    ],
)
def test_named_source_never_exposes_default_checkout(tmp_path, monkeypatch, text, expected):
    assert explicit_site(text) == expected
    client, rt, provider = start(tmp_path, monkeypatch)
    rt.jobs.computer_use.enabled = True
    provider.next_calls = []
    provider.final = "Please confirm the dates."
    send(client, text, "external-first")
    assert {t["name"] for t in provider.creations[-1]["agent"]["tools"]} == {"merchant_search"}
    assert routing.refusal(None, "hotel_rate_search", text)["error"] == "MERCHANT_SITE_REQUIRED"
    assert routing.refusal(None, "public_shop_search", text)["error"] == "MERCHANT_SITE_REQUIRED"
    assert not routing.refusal(None, "merchant_search", text)


def test_spoken_restatement_and_edit_do_not_reuse_a_misheard_modifier(tmp_path, monkeypatch):
    from desk.app import COOKIE
    from desk import voice_commerce, offer_review
    from desk.text_sessions import memory_context

    c, runtime, _ = start(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": c.cookies[COOKIE]}
    chat = runtime.voice.conversations.open(owner, memory_context(runtime, True)[0])
    chat.append_voice_fragment("user", "薄絨灰色的加大號短袖,數量是兩件", "recorded", 1)
    routing.mark_unclear(chat, ("other-stream", 1))
    assert not chat.items[-1].get("site_unclear")
    routing.mark_unclear(chat, ("recorded", 1))
    chat.append_voice_fragment("assistant", "你想在哪個網站查?", "recorded", 1)
    for n, words, color in [
        (2, "是淘寶網,淘寶,請在淘寶網上面找兩件灰色的加大碼短袖", "灰色"),
        (3, "我要改一下顏色,白色的,白雲的白,其他條件不變", "白色"),
    ]:
        turn = ("recorded", n)
        chat.append_voice_fragment("user", words, *turn)
        guess = {"product": "薄绒短袖T恤", "size": "XL", "color": color, "quantity": 2}
        card, spoken = voice_commerce.prepare(
            runtime,
            owner,
            chat,
            "fixture/" + str(n),
            {"site_query": guess},
            words,
            "zh",
            voice_turn=turn,
        )
        view = card["site_review"]
        assert view["source"] == "taobao" and view["query"]["quantity"] == 2
        assert parse_qs(urlsplit(view["search_url"]).query)["q"] == ["短袖T恤 " + color + " XL"]
        assert color in spoken["spoken_summary"] and "薄" not in spoken["spoken_summary"]
        offer_review.remember(chat, card, voice_turn=turn)
    assert not routing.only_color_changed("颜色和尺码都改了，其他不变")


def test_explicitly_requested_style_must_survive():
    from desk.merchant_sites.retail import restated_item

    q = SiteQuery(product="薄绒短袖T恤", color="白色", size="XL", quantity=2)
    assert restated_item(q, "请在淘宝找两件白色的XL薄绒短袖") == q


def test_site_selection_stays_on_topic():
    turns = [dict(role="user", text="用Booking.com订房")]
    assert route("广州四季酒店", turns) == "booking"
    assert route("2027年3月2日住一晚，两位", turns) == "booking"
    assert route("还是改在 Agoda 上", turns) == "agoda"
    assert not route("明天去香港，机票多少钱", turns)
    assert not route("明天的天气", turns)
    assert not route("查下京东的订单状态", turns)
    assert not route("帮我买 U 盘", turns)
    assert not route("查酒店", [dict(role="user", text="几点了？"), *turns])
    assert not route("换回 Nuitée", turns)
    assert not route("不在Booking.com上订房", turns)
    assert not route("帮我查香港的酒店")
    assert not route("去淘宝和京东之外的网站买T恤") == "jd"
    assert route("要能免费取消的，谢谢。", turns) == "booking"
    assert (
        route("其他条件不变，换成白色。", [dict(role="user", text="在淘宝查两件 XL 短袖")])
        == "taobao"
    )
    assert not route("不要了", turns)


def test_an_unclear_spoken_venue_does_not_authorize_the_default_catalogue():
    unclear = " 在桃園灰色嘅加大號短袖,數量係兩件"
    result = routing.refusal(None, "public_shop_search", unclear, ("voice", 5))
    assert result["error"] == "MERCHANT_SITE_UNCLEAR"
    assert routing.refusal(
        None, "public_shop_search", "再薄薄一点灰色的加大号短袖,数量是两件", ("voice", 5)
    )
    assert not routing.refusal(
        None, "public_shop_search", "麻烦推荐两件灰色 XL 的衣服", ("voice", 5)
    )
    assert (
        routing.refusal(None, "public_shop_search", "在桃園找兩件灰色的加大號短袖", ("voice", 5))[
            "error"
        ]
        == "MERCHANT_SITE_UNCLEAR"
    )
    assert not routing.refusal(
        None, "public_shop_search", "我在香港，想买两件白色 XL 的短袖", ("voice", 5)
    )
    assert not routing.refusal(None, "public_shop_search", "在 Shopify 搜白色短袖", ("voice", 5))
    assert routing.refusal(
        None, "hotel_rate_search", "在 Booking.com 或 Agoda 订酒店", ("voice", 5)
    )


@pytest.mark.parametrize(
    "caption",
    [
        "在广州两件灰色的加大号短袖，数量是两件",
        "再帮我找两件灰色的加大号短袖,数量是两件",
        "薄絨灰色的加大號短袖,數量是兩件",
        "在桃園找兩件灰色的加大號短袖",
    ],
)
def test_live_unclear_seller_leaves_a_clarification_and_no_new_order(
    tmp_path, monkeypatch, caption
):
    import asyncio
    from desk.app import COOKIE
    from test_voice_offer_continuity import spoken

    client, runtime, _ = start(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    event = asyncio.run(
        spoken(
            runtime,
            owner,
            None,
            caption,
            [("public_shop_search", {"query": "T-shirt", "quantity": 2})],
        )
    )
    assert event["type"] == "site_review" and event.get("site_review") is None
    assert "网站" in event["message"]
    with runtime.store.connection() as db:
        assert (
            db.execute("SELECT outcome FROM tool_calls WHERE tool='public_shop_search'").fetchone()[
                0
            ]
            == "MERCHANT_SITE_UNCLEAR"
        )
        assert not db.execute("SELECT 1 FROM site_offer_reviews").fetchone()


@pytest.mark.parametrize(
    "term",
    [
        "short-sleeve T-shirt",
        "short sleeve T-shirts",
        "short-sleeve shirts",
        "短袖 T 恤",
        "XL 纯白色短袖",
        "plain white tee",
    ],
)
def test_demo_store_searches_for_the_correct_category(term):
    from desk.merchant_sites.woo_demo import search_term

    assert search_term(term) == "T-shirt"
    assert search_term("long sleeve T-shirt") != "T-shirt"
    assert search_term("3-pack T-shirt") != "T-shirt"
    assert search_term("USB flash drive case") != "USB flash drive"


def test_inline_attributes_survive_a_broader_store_search():
    from desk.merchant_sites.woo_demo import product

    item = dict(
        id=21,
        type="simple",
        name="纯白 T恤 · Cotton crew T-shirt · White XL",
        is_in_stock=True,
        is_purchasable=True,
        sku="DEMO-CREW",
        prices=dict(currency_code="HKD", currency_minor_unit=2, price="7900"),
    )
    assert product(item, SiteQuery(product="XL short-sleeve T-shirt", color="solid white only"))
    assert not product(item, SiteQuery(product="black T-shirt"))
    assert not product(item, SiteQuery(product="L T-shirt", size="XL"))


@pytest.mark.parametrize(
    "words",
    [
        "请告诉我什么是云计算",
        "你是谁",
        "购买记录",
        "我想听音乐",
        "淘宝是谁创办的",
        "How did Amazon start?",
        "京东创始人叫什么",
        "去亚马逊雨林旅行",
        "请提醒我在淘宝买衣服",
    ],
)
def test_no_merchant_restriction_for_unrelated_work(words):
    from types import SimpleNamespace

    chat = SimpleNamespace(items=[dict(role="user", text="在淘宝查白色 T 恤")])
    context = {
        "user_message": words,
        "tools": [
            {"name": name}
            for name in ("merchant_search", "calendar_query", "prepare_owner_plan", "weather_query")
        ],
    }
    assert not routing.constrain(context, chat)
    assert {t["name"] for t in context["tools"]} == {
        "calendar_query",
        "prepare_owner_plan",
        "weather_query",
    }


@pytest.mark.parametrize(
    "words",
    [
        "除了淘宝和京东，在别的网站买",
        "去淘宝和京东之外的网站买T恤",
        "Buy shirts from another store, except Amazon and eBay",
        "用 Agoda 和 Booking.com 之外的平台订房",
    ],
)
def test_exclusion_applies_to_the_list_and_cannot_go_to_a_mixed_catalogue(words):
    assert explicit_site(words) == "choose"


def test_short_followup_avoids_switching_sellers_without_blocking_unrelated_tools():
    from types import SimpleNamespace

    chat = SimpleNamespace(items=[dict(role="user", text="在淘宝买 T 恤")])
    context = {
        "user_message": "两件吧",
        "tools": [
            {"name": name}
            for name in (
                "merchant_search",
                "calendar_query",
                "public_shop_search",
                "hotel_rate_search",
                "weather_query",
            )
        ],
    }
    assert routing.constrain(context, chat)
    assert {t["name"] for t in context["tools"]} == {
        "merchant_search",
        "calendar_query",
        "weather_query",
    }


def test_live_refuses_an_unrequested_catalogue_and_uses_the_spoken_site(tmp_path, monkeypatch):
    import asyncio
    from desk.app import COOKIE
    from test_voice_offer_continuity import spoken

    client, runtime, _ = start(tmp_path, monkeypatch)
    owner = {"kind": "owner", "session": client.cookies[COOKIE]}
    card = asyncio.run(
        spoken(
            runtime,
            owner,
            None,
            "请在淘宝买两件纯白色 XL 的 T 恤",
            [
                ("public_shop_search", {"query": "t-shirt"}),
                ("merchant_search", {"product": "纯白色 T 恤", "size": "XL", "quantity": 1}),
            ],
        )
    )
    view = card["site_review"]
    assert view["source"] == "taobao" and view["query"]["quantity"] == 2
    assert view["state"] == "handoff" and "尚未下单" in card["message"]
    with runtime.store.connection() as db:
        assert (
            db.execute("SELECT outcome FROM tool_calls WHERE tool='public_shop_search'").fetchone()[
                0
            ]
            == "MERCHANT_SITE_REQUIRED"
        )


@pytest.mark.parametrize(
    "bad", ["a@b.hk", "13812345678", "https://example.com", "护照号 A1234", "Hello\nhttps:////bad"]
)
def test_private_keywords_cannot_be_submitted(bad):
    with pytest.raises(ValueError):
        SiteQuery(product=bad)


def test_known_storage_size_is_not_a_shipping_address():
    assert SiteQuery(product="128 GB USB flash drive").product


def test_spoken_merchant_only_reads_back_validated_filters():
    from desk.merchant_sites.presentation import spoken_lookup

    view = dict(
        state="handoff",
        source="taobao",
        kind="product",
        query=dict(product="misheard place", color="白色", size="XL", quantity=2),
    )
    answer = spoken_lookup(view, True, "untrusted")
    assert "misheard" not in answer and "淘宝" in answer and "白色、XL、2 件" in answer
    assert "没有下单" in answer
    view["query"].update(color="untrusted", size="misheard place")
    assert (
        spoken_lookup(view, False, "ignored")
        == "On 淘宝, I kept quantity 2. No verified price and no order placed."
    )


@pytest.mark.parametrize(
    "words,expected",
    [
        ("我想在淘宝买两件 XL T 恤", 2),
        ("選第一件", None),
        ("选第 1 件", None),
        ("128 GB, 1个", 1),
        ("帮我在淘宝想见白色的加大码短袖", None),
        ("买一件，不对，换两件", 0),
        ("Buy two T-shirts", 2),
        ("find 128GB USB drives", None),
    ],
)
def test_merchant_counts_do_not_treat_a_position_as_consent(words, expected):
    assert routing.requested_units(words) == expected


def test_one_item_survives_specs_but_does_not_follow_a_change_of_store():
    from types import SimpleNamespace

    chat = SimpleNamespace(items=[dict(role="user", text="在 WooCommerce 测试店买一件白色 T 恤")])
    assert routing.units_in_request(chat, "要 XL 码", "woo") == 1
    assert routing.units_in_request(chat, "换成两件", "woo") == 2
    assert routing.units_in_request(chat, "换一家去淘宝", "taobao") is None
    assert routing.units_in_request(chat, "再买一个杯子", "woo") == 1


@pytest.mark.parametrize("color", ["solid white", "纯白色", "plain white", "pure white", "純白"])
def test_plain_white_needs_size_and_solid_color_evidence(color):
    from desk.merchant_sites.retail import variant

    q = SiteQuery(product="T-shirt", color=color, size="X-Large", quantity=2)
    assert variant(q, "纯白 T恤 · Cotton crew T-shirt · White XL")
    assert not variant(q, "纯白 T恤 · Cotton crew T-shirt · White XXL")
    assert not variant(q, "White XL with printed logo")
    assert not variant(q, "Solid white XL 3-pack")
