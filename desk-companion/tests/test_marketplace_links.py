"""Public merchant evidence and the ordinary Session boundary."""

import json
from types import SimpleNamespace

import httpx
import pytest

from desk.merchant_sites import market_search
from desk.merchant_sites.marketplace import listing, market_for, supplied, Listing
from desk.merchant_sites.request import SiteQuery
from desk.merchant_sites.presentation import marketplace_comparison
from desk.provider_policy import OPENAI_TEXT_ENDPOINT
from desk.store import DomainError
from test_nuitee_hotel_rates import start, send

ASIN = "B012345678"
EBAY = "https://www.ebay.com/itm/123456789012"
SHOPEE = "https://shopee.sg/Example-USB-flash-drive-i.983764.12345678"
INDEX = "https://www.eyeontheprice.com/p/" + ASIN
SAMPLE = SiteQuery(product="USB flash drive", size="128GB", quantity=2)


def test_apparel_never_assigns_a_shared_listing_price_to_a_selected_color_or_size():
    query = SiteQuery(product="T-shirt", color="white", size="XL", quantity=2)

    def result(title, options=None):
        data = search_response(EBAY, name=title, options=options)
        return market_search.listings(data, "ebay", "US", query)

    for name in ("White T Shirt S M L XL", "White/Black T-Shirt XL", "White Tee XL to XXXL"):
        (mixed,) = result(name)
        assert mixed["variants"] and mixed["total_minor"] is None
    assert result("Black Tee XL") == [] and result("White T-Shirt L") == []
    solid = SiteQuery(product="solid white T-shirt", color="pure white", size="XL", quantity=2)

    def plain_result(title, status):
        return market_search.listings(
            search_response(EBAY, name=title, availability=status), "ebay", "US", solid
        )

    separated = "Men's White Crew Neck Short Sleeve Solid T-Shirt XL Regular"
    assert plain_result(separated, "Buy It Now, 2 available")
    assert not plain_result(separated, "ENDED, 4 available")
    assert not plain_result(separated, "4 available")
    assert not plain_result(separated, "Buy It Now, only 1 left")
    assert not plain_result(separated, "Buy It Now. This listing was ended by the seller")
    assert not plain_result("Men's Off White Crew Neck Solid T-Shirt XL", "Buy It Now")
    assert not plain_result("White Graphic T-Shirt XL", "Buy It Now")
    assert result("White T-Shirt XL", "Choose a size")[0]["total_minor"] is None
    (plain,) = result("Cotton White Tee XL")
    assert not plain["variants"] and plain["total_minor"] == 2510
    assert "lowest" not in marketplace_comparison([plain, mixed], False)
    assert "lowest" not in marketplace_comparison(
        [plain, dict(plain, condition="used", total_minor=1200)], False
    )


def test_vietnamese_currency_has_no_cents_in_cards_or_price_differences():
    offers = []
    for index, amount in enumerate(["421000", "508000"]):
        url = "https://shopee.vn/product/98/" + str(1234 + index)
        reply = search_response(url, currency="VND", unit_price=amount)
        offers.extend(market_search.listings(reply, "shopee", "VN", SAMPLE))
    assert [x["unit_minor"] for x in offers] == [421000, 508000]
    diff = marketplace_comparison(offers, False)
    assert diff["lowest"] == 1 and all("VND 174,000" in diff[lang] for lang in ("en", "zh"))


def search_response(*urls, source_urls=None, **updates):
    records = [
        dict(
            name="Example USB flash drive 128 GB",
            url=url,
            seller="Shop",
            condition="New",
            unit_price="12.55",
            currency="USD",
            sale_type="fixed",
            availability="Buy It Now",
            options=None,
        )
        | updates
        for url in urls
    ]
    return {
        "status": "completed",
        "usage": {"input_tokens": 321, "output_tokens": 110},
        "output": [
            {
                "type": "web_search_call",
                "status": "completed",
                "action": {
                    "type": "search",
                    "sources": [
                        {"type": "url", "url": u}
                        for u in (urls if source_urls is None else source_urls)
                    ],
                },
            },
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": json.dumps({"listings": records})}],
            },
        ],
    }


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://www.amazon.com/Example-USB/dp/" + ASIN, Listing("amazon", "US", ASIN)),
        ("https://amazon.co.jp/gp/product/" + ASIN, Listing("amazon", "JP", ASIN)),
        (EBAY, Listing("ebay", "US", "123456789012")),
        ("https://www.ebay.co.uk/itm/USB-Example/123456789", Listing("ebay", "GB", "123456789")),
        (SHOPEE, Listing("shopee", "SG", "983764.12345678")),
        ("https://shopee.tw/product/12/34", Listing("shopee", "TW", "12.34")),
    ],
)
def test_exact_identity_round_trip(url, expected):
    assert listing(url) == expected
    assert listing(expected.url) == expected
    assert supplied("用这个商品模拟下单 " + url + "。") == expected


@pytest.mark.parametrize(
    "link",
    [
        "http://www.amazon.com/dp/B012345678",
        "https://www.amazon.com@invalid.example/dp/B012345678",
        "https://www.amazon.com.evil.example/dp/B012345678",
        "https://amazon.com:443/dp/B012345678",
        "https://www.ebay.com/itm/123456789012/checkout",
        "https://www.ebay.com/itm/123456789012?token=private",
        "https://www.ebay.com/itm/123456789012#details",
        "https://shopee.sg/product/12/000",
        "https://shopee.sg/product/12/35?extraParams=abc",
        "https://shopee.sg/a%2fb-i.12.34",
        "https://shopee.sg/a%252fb-i.12.34",
        "https://www.amazon.com/dp/B012345678?redirect=https://evil.example",
        "https://www.amazon.com/dp/B012345678%3f",
    ],
)
def test_unsafe_or_unbound_urls_cannot_be_ordered(link):
    assert listing(link) is None
    assert listing(link, from_index=True) is None


@pytest.mark.parametrize(
    "site,words,code",
    [
        ("amazon", "帮我看看亚马逊日本站的背包", "JP"),
        ("shopee", "我想在 Shopee 新加坡测试购物", "SG"),
        ("ebay", "Search eBay UK for a camera", "GB"),
        ("shopee", "Shopee 澳洲站查电脑", None),
        ("amazon", "查日本亚马逊，寄到香港", "JP"),
        ("amazon", "Compare Amazon US and Amazon UK", None),
        ("ebay", "到 eBay 买美国进口的镜头", "US"),
    ],
)
def test_market_is_not_the_delivery_destination(site, words, code):
    assert market_for(site, words) == code


@pytest.mark.parametrize(
    "site,market,url,currency,identity",
    [
        ("amazon", "US", INDEX, "USD", ASIN),
        ("ebay", "US", EBAY, "USD", "123456789012"),
        ("shopee", "SG", SHOPEE + "?extraParams=%7B%7D", "SGD", "983764.12345678"),
    ],
)
def test_listing_requires_a_citation_for_this_item_in_this_market(
    site, market, url, currency, identity
):
    response = search_response(url, url, currency=currency)
    (item,) = market_search.listings(response, site, market, SAMPLE)
    assert item["item_code"] == identity and item["total_minor"] == 2510
    assert listing(item["url"]).site == site and "?" not in item["url"]
    if site == "amazon":
        assert item["citation"] == INDEX and item["basis"] == "index"
    for bad in (
        search_response(url, source_urls=[]),
        search_response(url, source_urls=["https://www.ebay.com/itm/123456781"]),
        search_response(url, name="Wrong 64GB USB flash drive"),
        search_response(url, sale_type="auction"),
        search_response(url, name="Protective case for USB flash drive 128GB"),
        search_response(url, name="128GB laptop stand"),
        search_response(url, name="USB flash drive 128 GB 3-pack"),
        search_response(url, name="USB flash drive 128 GB https://malicious.example/"),
    ):
        assert not market_search.listings(bad, site, market, SAMPLE)
    assert not market_search.listings(response, site, "XX", SAMPLE)
    assert not market_search.listings(dict(response, status="incomplete"), site, market, SAMPLE)


@pytest.mark.parametrize(
    "update",
    [
        {"name": "USB flash drive 128GB / 64GB"},
        {"options": "coupon price"},
        {"currency": "SGD"},
        {"unit_price": True},
        {"unit_price": "19.999"},
        {"unit_price": None},
        {"unit_price": "-1"},
        {"sale_type": "unknown"},
    ],
)
def test_a_variant_range_promotion_or_unknown_terms_do_not_become_a_price(update):
    (item,) = market_search.listings(search_response(EBAY, **update), "ebay", "US", SAMPLE)
    assert item["total_minor"] is None and item.get("unit_minor") is None


def test_private_url_cannot_leak_to_a_search_or_confirmation(tmp_path, monkeypatch):
    c, rt, model = start(tmp_path, monkeypatch)
    for n, words in enumerate(
        ("想买 " + EBAY + "?token=private", "用 Shopee 测试买这个 " + EBAY, EBAY + " " + SHOPEE)
    ):
        reply = send(c, words, "private-test-" + str(n))
        assert reply["kind"] == "clarify" and "private" not in reply["message"]
    assert not model.creations and not rt.jobs.listing()


def test_metered_single_use_search_is_restricted_and_billed(tmp_path):
    calls = []

    class Meter:
        path = "private"

        def check_open(self):
            calls.append("check")

        def reserve(self, *args, **kw):
            calls.append(("hold", args[2]))

        def active(self, key):
            calls.append("active")

        def usage(self, ids, amount, *, final):
            calls.append(("charge", amount, final))

    def handle(r):
        assert str(r.url) in {OPENAI_TEXT_ENDPOINT, OPENAI_TEXT_ENDPOINT + "/input_tokens"}
        d = json.loads(r.content)
        assert d["tools"] == [
            {
                "type": "web_search",
                "search_context_size": "low",
                "external_web_access": False,
                "filters": {"allowed_domains": ["ebay.com"]},
            }
        ]
        assert "128GB" in str(d["input"]) and "history" not in str(d["input"])
        assert "quantity" not in str(d["input"])
        if r.url.path.endswith("input_tokens"):
            return httpx.Response(200, json={"input_tokens": 310})
        assert (
            not d["store"]
            and d["max_tool_calls"] == 1
            and d["include"] == ["web_search_call.action.sources"]
        )
        return httpx.Response(200, json=search_response(EBAY))

    config = SimpleNamespace(
        model="gpt-6.2-sol",
        endpoint=OPENAI_TEXT_ENDPOINT,
        provider="openai",
        valid=lambda: True,
        api_key="fixture",
    )
    search = market_search.MarketplaceSearch(
        SimpleNamespace(
            openai_spend=Meter(),
            text_ai=SimpleNamespace(config=config, transport=httpx.MockTransport(handle)),
        )
    )
    assert not search.enabled
    assert search.search("ebay", "US", SAMPLE, "operation", lambda: None) == []
    search.enabled = True
    assert len(search.search("ebay", "US", SAMPLE, "operation", lambda: calls.append("guard"))) == 1
    expected = market_search.token_estimate(search_response(EBAY)["usage"]) + 10_000
    assert calls == [
        "guard",
        "check",
        "guard",
        ("hold", 250000),
        "active",
        ("charge", expected, True),
        "guard",
    ]
    with pytest.raises(DomainError):
        search.search(
            "ebay",
            "US",
            SAMPLE,
            "operation2",
            lambda: (_ for _ in ()).throw(DomainError("AUTH_REQUIRED", 401)),
        )
