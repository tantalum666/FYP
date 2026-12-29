"""Load the same compiled UI after losing a file on the first navigation."""

import os
from pathlib import Path
import re
import socket

import pytest

from ui_fixture_paths import CHROME, compiled_fixture, stop_fixture


@pytest.fixture
def page_and_origin(tmp_path):
    ui = pytest.importorskip("playwright.sync_api")
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    seed = (
        "import uvicorn\n"
        "from desk.app import create_app\n"
        f"app=create_app({str(tmp_path)!r},password='fixture',scheduler=False,connector_configs=(),development_origin={base!r})\n"
        f"uvicorn.run(app,host='127.0.0.1',port={port},log_level='warning')"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DESK_", "OPENAI_", "SHOPIFY_"))}
    server = compiled_fixture(seed, root, {**env, "PYTHONPATH": str(root / "backend")}, port)
    try:
        with ui.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME, headless=True)
            page = browser.new_page(service_workers="block")
            page.set_default_timeout(6000)
            yield page, base
            browser.close()
    finally:
        stop_fixture(server)


def test_retry_only_the_missing_style_before_opening_the_conversation(page_and_origin):
    page, base = page_and_origin
    sheets, messages = [], []

    def lose_once(route):
        sheets.append(route.request.url)
        if len(sheets) == 1:
            return route.abort()
        route.continue_()

    page.route("**/assets/index-*.css", lose_once)
    page.on("request", lambda req: messages.append(req.method)
            if req.method == "POST" and "/assistant/messages" in req.url else None)
    page.goto(base + "/?page=assistant&lang=zh")
    box = page.locator("textarea:visible").last
    box.wait_for()
    assert len(sheets) == 2 and sheets[0] == sheets[1]
    assert page.evaluate("getComputedStyle(document.body).fontFamily.includes('Inter')")
    box.fill("你好 Alice")
    page.get_by_role("button", name="发送消息").click()
    page.get_by_text("我在。今天想先做点什么？").wait_for()
    assert messages == ["POST"]


@pytest.mark.parametrize(("path", "surface", "attempts"), [
    ("**/assets/index-*.css", "phone", 2),
    ("**/assets/index-*.js", "web", 1),
    ("**/assets/DeviceApp-*.js", "device", 2),  # preload and import
])
def test_unavailable_shell_has_a_manual_way_back_without_writes(page_and_origin, path, surface, attempts):
    page, base = page_and_origin
    missing = []
    posts = []
    documents = []

    def block(route):
        missing.append(route.request.url)
        route.abort()

    page.route(path, block)
    page.on("request", lambda req: documents.append(req.url) if req.is_navigation_request() else None)
    page.on("request", lambda req: posts.append(req.url) if req.method == "POST" else None)
    url = base + "/?page=assistant&lang=zh&surface=" + surface
    page.goto(url)
    reload_control = page.get_by_text(re.compile(r"重新加载|Reload"))
    reload_control.first.wait_for()
    assert documents == [url]
    assert len(missing) == attempts and not page.locator("textarea:visible").count()
    # Automatic local sign-in may run before a lazy display bundle is fetched.
    assert all(url.endswith("/api/session/connect") for url in posts)
    page.unroute(path, block)
    reload_control.first.click()
    page.locator("textarea:visible").last.wait_for()
    # The loaded calendar subsequently writes its date and view to history.
    assert documents == [url, url]
    assert all(url.endswith("/api/session/connect") for url in posts)


def test_short_phone_viewport_keeps_the_original_draft_and_separate_tap_targets(page_and_origin):
    page, base = page_and_origin
    page.set_viewport_size({"width": 320, "height": 568})
    page.goto(base + "/?page=assistant&lang=zh&surface=phone")
    field = page.locator("textarea:visible").last
    draft = "核对行李后再看看哪一天从东京回来合适。先不要改日历。" * 4
    field.fill(draft)
    field.focus()
    # The software keyboard changes the visible area without changing the
    # screen's orientation. No app-specific test switch is needed.
    page.evaluate("""() => {
      Object.defineProperty(visualViewport, 'height', { configurable:true, get: () => 285 });
      visualViewport.dispatchEvent(new Event('resize'));
    }""")
    scene = page.locator('.alice-scene[data-closeup]')
    # The holder can exist while the controls still occupy that space. Wait
    # for a genuinely visible greeting target or its reduced-motion image.
    scene.locator(".alice-hello, img").wait_for()
    page.get_by_role("button", name="发送消息").wait_for()
    frame = scene.bounding_box()
    header = page.get_by_role("button", name="计划", exact=True).bounding_box()
    controls = page.locator(".phone-conversation-toggle").bounding_box()
    assert frame["height"] >= 44 and frame["y"] >= header["y"] + header["height"] + 6
    assert controls["y"] >= frame["y"] + frame["height"] + 6
    assert field.evaluate("el => el.getBoundingClientRect().bottom <= visualViewport.height")
    field.blur()
    page.evaluate("() => { delete visualViewport.height; visualViewport.dispatchEvent(new Event('resize')); }")
    scene.wait_for(state="detached")
    assert field.input_value() == draft
