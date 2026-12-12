"""A single checked product may have two checkout paths before the owner chooses one."""
import os
from pathlib import Path
import socket

import pytest

from ui_fixture_paths import CHROME, compiled_fixture, stop_fixture


def test_shopify_checkout_does_not_multiply_when_the_composer_updates(tmp_path):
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
rt.shop_catalogue.api.transport = httpx.MockTransport(Catalog().handle)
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
            box = page.get_by_role("textbox", name="向助理发送消息")
            send = page.get_by_role("button", name="发送消息", exact=True)
            box.fill("帮我找两本笔记本")
            send.click()
            page.locator(".real-product-choice").click()
            guest = page.get_by_role("button", name="向商家索取结账明细")
            guest.wait_for()
            # Trigger repeated renders, as live captions do, without a paid model.
            box.press_sequentially("那就模拟付款")
            assert page.locator("details.shopify-test").count() == 1
            assert guest.count() == 1
            send.click()
            draft = page.get_by_role("button", name="创建测试草稿")
            draft.wait_for()
            assert guest.count() == 0 and draft.count() == 1
            draft.click()
            checkout = page.get_by_role("link", name="打开测试结账页")
            checkout.wait_for()
            page.reload(wait_until="domcontentloaded")
            checkout.wait_for()
            assert checkout.count() == 1 and draft.count() == 0 and guest.count() == 0
            browser.close()
    finally:
        stop_fixture(server)
