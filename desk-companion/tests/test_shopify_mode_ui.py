"""A single checked product may have two checkout paths before the owner chooses one."""
import os
from pathlib import Path
import socket

import pytest

from ui_fixture_paths import CHROME, compiled_fixture, stop_fixture


@pytest.fixture
def store_page(tmp_path):
    ui = pytest.importorskip("playwright.sync_api")
    root = Path(__file__).resolve().parents[1]
    if not Path(CHROME).is_file() or not (root / "frontend/dist/index.html").is_file():
        pytest.skip("local compiled frontend and Chrome required")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DESK_", "OPENAI_", "SHOPIFY_"))}
    env.update(
        PYTHONPATH=os.pathsep.join([str(root / "backend"), str(root / "tests")]),
        DESK_SHOPIFY_DEV_PROFILE=str(tmp_path / "not-enrolled"),
        DESK_VOICE_PROVIDER="none",
    )
    seed = f"""
import httpx, uvicorn
from desk.app import create_app
from desk.shopify_development import DevStore
from session_protocol_fixture import install_session_protocol
from test_shopify_catalogue import Catalog
from test_shopify_development import Shopify, ACCOUNT
app = create_app({str(tmp_path / "desk")!r}, password="fixture", scheduler=False,
                 connector_configs=(), development_origin={base!r})
rt = app.state.runtime
seller = Catalog()
seller.options = [dict(name="Color", label="Navy"), dict(name="Size", label="A5")]
seller.variant_title = "Current paper notebook"
rt.shop_catalogue.api.transport = httpx.MockTransport(seller.handle)
rt.shop_catalogue.dev_orders.provider = DevStore(ACCOUNT, httpx.MockTransport(Shopify().handle))
install_session_protocol(rt).next_calls = [("public_shop_search", {{"query":"notebook","quantity":2}})]
uvicorn.run(app, host="127.0.0.1", port={port}, log_level="warning", access_log=False)
"""
    server = compiled_fixture(seed, root, env, port)
    try:
        with ui.sync_playwright() as engine:
            browser = engine.chromium.launch(executable_path=CHROME, headless=True)
            context = browser.new_context(viewport={"width": 1152, "height": 780}, service_workers="block")
            context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort())
            assert context.request.post(
                base + "/api/session", data={"username": "owner", "password": "fixture"},
                headers={"X-Desk-Request": "1", "Origin": base},
            ).ok
            page = context.new_page()
            page.set_default_timeout(10000)
            page.add_init_script('localStorage.setItem("desk.language","zh")')
            page.goto(base + "/?page=assistant&conversation=open", wait_until="domcontentloaded")
            yield page, base
            browser.close()
    finally:
        stop_fixture(server)


def test_shopify_checkout_does_not_multiply_when_the_composer_updates(store_page):
    page, _ = store_page
    box = page.get_by_role("textbox", name="向助理发送消息")
    send = page.get_by_role("button", name="发送消息", exact=True)
    box.fill("帮我找两本笔记本")
    send.click()
    page.locator(".real-product-choice").click()
    guest = page.get_by_role("button", name="向商家索取结账明细")
    guest.wait_for()
    detail = page.locator(".real-product-detail")
    review = detail.inner_text()
    assert review.count("Current paper notebook") == 1
    assert "Navy" in review and "A5" in review and "数量 2" in review
    assert "Fixture Stationery" in review and "HK$49.98" in review
    guide = page.get_by_text("测试网关怎么填？", exact=True)
    assert guide.count() == 0
    # Trigger repeated renders, as live captions do, without a paid model.
    box.press_sequentially("那就模拟付款")
    assert page.locator("details.shopify-test").count() == 1
    assert guest.count() == 1
    send.click()
    draft = page.get_by_role("button", name="创建测试草稿")
    draft.wait_for()
    assert guest.count() == 0 and draft.count() == 1
    assert guide.count() == 0 and "Navy" in detail.inner_text()
    page.set_viewport_size({"width": 390, "height": 844})
    assert detail.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    draft.click()
    checkout = page.get_by_role("link", name="打开测试结账页")
    checkout.wait_for()
    guide.click()
    assert "Test payment gateway" in detail.inner_text() and "111" in detail.inner_text()
    assert detail.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    page.set_viewport_size({"width": 1152, "height": 780})
    page.reload(wait_until="domcontentloaded")
    checkout.wait_for()
    assert checkout.count() == 1 and draft.count() == 0 and guest.count() == 0
    assert guide.count() == 1
    page.get_by_role("button", name="更多助理选项").click()
    page.get_by_role("button", name="购买记录", exact=True).click()
    page.get_by_role("button", name="Shopify 测试结账", exact=False).click()
    verify = page.get_by_role("button", name="核验原单")
    verify.wait_for()
    # The chat stays mounted behind history. Only a fresh, successful
    # verification can expose the invoice and guide inside a receipt.
    receipt = page.locator(".purchase-detail")
    assert not detail.is_visible()
    assert receipt.locator(".shopify-test-guide, a").count() == 0
    assert page.locator(".shopify-test-guide:visible").count() == 0
    verify.click()
    page.get_by_role("link", name="继续测试付款").wait_for()
    assert receipt.locator(".shopify-test-guide").count() == 1
    assert page.locator(".shopify-test-guide:visible").count() == 1
    # A failed second provider check cannot leave the previous verification
    # label or a resumable invoice on the visible receipt.
    page.route("**/purchases/shopify/**", lambda r: r.fulfill(
        status=409, json={"error": {"code": "PURCHASE_ORIGINAL_UNAVAILABLE"}},
    ), times=1)
    verify.click()
    page.get_by_text("暂未取得原商户的最新回执。", exact=False).wait_for()
    assert "已从原商户核验" not in receipt.inner_text()
    assert "上次记录" in receipt.inner_text()
    assert receipt.get_by_role("link").count() == 0
    verify.click()
    receipt.get_by_role("link", name="继续测试付款").wait_for()


def test_alert_requires_approval_and_survives_reopening_on_phone(store_page):
    page, base = store_page
    request = page.context.request
    watches = base + "/api/assistant/price-watches"
    box = page.get_by_role("textbox", name="向助理发送消息")
    submit = page.get_by_role("button", name="发送消息", exact=True)
    start = page.get_by_role("button", name="开始到价提醒", exact=True)
    box.fill("帮我找两本笔记本")
    submit.click()
    page.get_by_role("button", name="按条件盯价").wait_for()
    box.fill("两本加起来低于四十港元就通知我，先别买。")
    submit.click()
    panel = page.locator("section.price-watches")
    start.wait_for()
    assert panel.locator('input[type="number"]').input_value() == "39.99"
    assert "× 2" in panel.inner_text()
    assert not request.get(watches).json()["watches"]
    page.set_viewport_size({"width": 390, "height": 844})
    start.scroll_into_view_if_needed()
    assert panel.evaluate("e => e.scrollWidth <= e.clientWidth+1")
    assert start.evaluate("e=>{const r=e.getBoundingClientRect();return r.top>=0 && r.bottom<=innerHeight}")
    start.click()
    row = panel.locator(".price-watch-row")
    row.wait_for()
    active = request.get(watches).json()["watches"]
    assert len(active) == 1 and active[0]["ceiling_minor"] == 3999
    page.reload(wait_until="domcontentloaded")
    box.fill("查看我的价格提醒")
    submit.click()
    row.wait_for()
    assert row.count() == 1 and "39.99" in row.inner_text()
    assert not page.locator(".shopify-test-guide, .shopping-payment").count()
    assert [a["id"] for a in request.get(watches).json()["watches"]] == [active[0]["id"]]


def test_repeated_timestamp_retains_turns_and_only_the_new_quantity_card(store_page):
    from datetime import UTC, datetime
    from playwright.sync_api import expect

    page, _ = store_page
    page.clock.set_fixed_time(datetime.now(UTC))
    box = page.get_by_role("textbox", name="向助理发送消息")
    send = page.get_by_role("button", name="发送消息", exact=True)

    def message(text):
        box.fill(text)
        with page.expect_response("**/api/assistant/messages/stream") as posted:
            send.click()
        assert posted.value.ok
        posted.value.finished()

    message("帮我找两本笔记本")
    expect(page.locator(".real-product-choice")).to_have_count(1)
    message("改成三本")
    expect(page.locator(".assistant-turn.user")).to_have_count(2)
    expect(page.locator(".real-product-choice")).to_have_count(1)
    message("就第一款")
    expect(page.locator(".assistant-turn.user")).to_have_count(3)
    expect(page.locator(".real-product-detail")).to_contain_text("数量 3")
    expect(page.locator(".real-product-detail")).to_contain_text("HK$74.97")
    expect(page.locator(".real-product-choice")).to_have_count(1)
