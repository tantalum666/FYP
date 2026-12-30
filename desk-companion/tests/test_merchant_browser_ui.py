"""A delayed GET cannot re-enable an already declined browsing grant."""

from test_shopify_mode_ui import store_page  # noqa: F401


def test_official_ebay_sandbox_link_stays_with_ebay(store_page):  # noqa: F811
    page, _ = store_page
    page.set_viewport_size({"width": 320, "height": 640})
    link = "https://sandbox.ebay.com/itm/Example/123456789012"
    page.get_by_role("textbox", name="向助理发送消息").fill("打开 eBay 官方沙盒 " + link)
    page.get_by_role("button", name="发送消息", exact=True).click()
    card = page.get_by_role("region", name="eBay Sandbox")
    destination = card.get_by_role("link", name="在 eBay 沙盒查看")
    assert destination.get_attribute("href") == link
    assert destination.get_attribute("referrerpolicy") == "no-referrer"
    assert not card.get_by_role("button").count()
    assert "尚未收到订单回执" in card.inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_old_proposals_do_not_resurrect_cancelled_seller_lookup(store_page):  # noqa: F811
    page, base = store_page
    page.locator("textarea:visible").last.fill(
        "请先查这件商品的价格。https://www.example.org/shoes"
    )
    page.get_by_role("button", name="发送消息", exact=True).click()
    card = page.locator(".browser-research-review")
    card.get_by_role("button", name="允许云端浏览").wait_for()
    held = []

    def delay(route):
        older = route.fetch()
        assert older.ok and older.json()["proposals"]
        held.append((route, older))

    page.route("**/api/assistant/proposals", delay, times=1)
    try:
        for _ in range(60):
            if held:
                break
            page.wait_for_timeout(100)
        assert held
        card.get_by_role("button", name="取消", exact=True).click()
        page.get_by_text("草稿已取消。", exact=True).wait_for()
        assert not page.context.request.get(base + "/api/assistant/proposals").json()["proposals"]
        # Capture even a short interval in which the old action would be clickable.
        page.evaluate("""() => {
            window.resurrected = false;
            const observer = new MutationObserver(() => {
              if (document.querySelector('.browser-research-review button.primary:enabled'))
                window.resurrected = true;
            });
            observer.observe(document.body, {subtree:true, childList:true, attributes:true});
        }""")
        assert card.count() == 0
    finally:
        if held:
            route, older = held[0]
            with page.expect_response(
                lambda response: response.url.endswith("/api/assistant/proposals")
            ) as released:
                route.fulfill(response=older)
            assert released.value.json()["proposals"]
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
    )
    assert page.evaluate("() => !window.resurrected") and card.count() == 0
