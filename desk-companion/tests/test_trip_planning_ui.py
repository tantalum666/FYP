"""Exercise the built workspace in Chrome with test calendars and supplier responses."""

import os
import socket
from pathlib import Path

import pytest
from ui_fixture_paths import CHROME, compiled_fixture, stop_fixture


@pytest.fixture
def trip_page(tmp_path):
    ui = pytest.importorskip("playwright.sync_api")
    root = Path(__file__).resolve().parents[1]
    if not Path(CHROME).is_file() or not (root / "frontend/dist/index.html").is_file():
        pytest.skip("local compiled frontend and Chrome required")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("DESK_", "OPENAI_", "SHOPIFY_"))
    }
    env.update(
        PYTHONPATH=os.pathsep.join([str(root / "backend"), str(root / "tests")]),
        DESK_VOICE_PROVIDER="none",
        DESK_TRAVEL_SUPPLIER="nuitee",
        DESK_NUITEE_SANDBOX_PROFILE=str(tmp_path / "sandbox"),
    )
    seed = f"""
import uvicorn
from pathlib import Path
from desk.app import create_app, COOKIE
from fastapi.testclient import TestClient
from session_protocol_fixture import install_session_protocol
from test_nuitee_hotel_rates import seal
from test_trip_planning import World, NOW
seal(Path({str(tmp_path / "sandbox")!r}), "sand_"+"y"*18, "pk_test_"+"z"*18)
app = create_app({str(tmp_path / "desk")!r}, password="fixture",scheduler=False,clock=lambda:NOW,
                 development_origin={base!r},connector_configs=())
rt = app.state.runtime
client = TestClient(app)
client.cookies.set(COOKIE,rt.store.create_owner_session())
world = World(client,rt,install_session_protocol(rt))
world.rows=[dict(start=dict(date="2030-04-27"), end=dict(date="2030-04-28"))]
uvicorn.run(app,host="127.0.0.1",port={port},log_level="warning",access_log=False)
"""
    server = compiled_fixture(seed, root, env, port)
    try:
        with ui.sync_playwright() as engine:
            browser = engine.chromium.launch(executable_path=CHROME, headless=True)
            ctx = browser.new_context(
                viewport={"width": 1190, "height": 800}, service_workers="block"
            )
            ctx.route(
                "**/*",
                lambda r: r.continue_() if r.request.url.startswith(base + "/") else r.abort(),
            )
            assert ctx.request.post(
                base + "/api/session",
                data={"username": "owner", "password": "fixture"},
                headers={"X-Desk-Request": "1", "Origin": base},
            ).ok
            page = ctx.new_page()
            page.set_default_timeout(10000)
            page.clock.set_fixed_time("2030-04-18T03:00:00Z")
            page.add_init_script('localStorage.setItem("desk.language","zh")')
            page.goto(base + "/?page=assistant&conversation=open", wait_until="domcontentloaded")
            yield page
            browser.close()
    finally:
        stop_fixture(server)


def test_reopen_tab_then_choose_what_is_actually_on_screen(trip_page):
    from playwright.sync_api import expect

    page = trip_page
    box = page.get_by_role("textbox", name="向助理发送消息")

    def ask(words):
        box.fill(words)
        page.get_by_role("button", name="发送消息", exact=True).click()
        expect(box).to_have_value("")

    ask("我想去东京玩")
    card = page.locator(".trip-plan:visible")
    expect(card).to_contain_text("桌面与 Google 日历")
    first = card.locator(".trip-choices button").first
    second = card.locator(".trip-choices button").nth(1)
    expect(first).to_have_attribute("aria-pressed", "true")
    assert "4月27日" not in card.locator(".trip-date").inner_text()
    for w in (1190, 390, 320):
        page.set_viewport_size({"width": w, "height": 844})
        assert card.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    second.click()
    expect(second).to_have_attribute("aria-pressed", "true")
    expect(card.locator(".trip-comparison")).to_contain_text("省 HK$")
    expect(card.locator(".trip-comparison")).to_contain_text("少玩约")
    price = second.locator("b").inner_text()
    details = card.locator(".trip-split").inner_text()
    page.reload(wait_until="domcontentloaded")
    expect(second).to_have_attribute("aria-pressed", "true")
    ask("就这套")
    expect(card.get_by_role("button", name="查看航班")).to_be_visible()
    expect(second).to_have_attribute("aria-pressed", "true")
    expect(second.locator("b")).to_have_text(price)
    expect(card.locator(".trip-split")).to_have_text(details)
    card.get_by_role("button", name="查看房型").click()
    expect(page.get_by_text("Nuitée 酒店沙盒", exact=False).last).to_be_visible()
    expect(card).to_have_count(0)
    assert not page.locator("vite-error-overlay").count()
