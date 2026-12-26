"""The same saved turn timing must be visible on desktop and narrow Web clients."""

import os
from pathlib import Path
import socket

import pytest

from ui_fixture_paths import CHROME, compiled_fixture, evidence_root, stop_fixture

ui = pytest.importorskip("playwright.sync_api")


def test_live_timing_round_trip_without_a_microphone_or_a_paid_session(tmp_path):
    if not os.access(CHROME, os.X_OK):
        pytest.skip("local Chrome is required")
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    origin = f"http://127.0.0.1:{port}"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DESK_", "OPENAI_"))}
    env.update(PYTHONPATH=str(root / "backend"), DESK_VOICE_PROVIDER="openai_live",
               DESK_VOICE_MODEL="gpt-live-1.1", DESK_VOICE_API_KEY="fixture")
    seed = (
        "import uvicorn\nfrom desk.app import create_app\n"
        f"app = create_app({str(tmp_path)!r}, development_origin={origin!r}, "
        "password='fixture', scheduler=False, commerce_worker=False, connector_configs=())\n"
        f"uvicorn.run(app, host='127.0.0.1', port={port}, log_level='warning', access_log=False)"
    )
    process = compiled_fixture(seed, root, env, port)
    evidence = evidence_root("live12")
    evidence.mkdir(parents=True, exist_ok=True)
    try:
        with ui.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME)
            page = browser.new_page()
            errors, calls, console = [], [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: console.append(m.text) if m.type in ("error", "warning") else None)
            page.on("request", lambda req: calls.append(req.url) if req.url.endswith("/tickets") else None)
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(origin + "/") else r.abort())
            assert page.request.post(origin + "/api/session", data={"username": "owner", "password": "fixture"},
                                     headers={"X-Desk-Request": "1"}).ok
            page.add_init_script('localStorage.setItem("desk.language","zh")')
            page.goto(origin + "/?page=assistant&settings=reminders", wait_until="domcontentloaded")
            timing = page.get_by_role("combobox", name="语音回复时机", exact=True)
            save = page.get_by_role("button", name="保存偏好", exact=True)
            ui.expect(timing).to_have_value("medium", timeout=20000)
            assert page.title() == "Desk Companion" and page.url.startswith(origin + "/")
            assert timing.locator("option").all_text_contents() == ["多等一下", "自然", "尽快回答"]
            for w, h, choice in [(1267, 800, "low"), (390, 844, "high"), (1267, 800, "medium")]:
                page.set_viewport_size({"width": w, "height": h})
                timing.select_option(choice)
                ui.expect(timing).to_have_value(choice)
                save.click()
                ui.expect(page.get_by_text("偏好已保存。", exact=True)).to_be_visible()
                page.reload(wait_until="domcontentloaded")
                ui.expect(timing).to_have_value(choice, timeout=15000)
                timing.scroll_into_view_if_needed()
                assert timing.evaluate("el => el.getBoundingClientRect().right <= innerWidth")
                assert page.locator("vite-error-overlay").count() == 0
                if choice != "medium":
                    page.screenshot(path=str(evidence / f"{w}.png"))
                    timing.locator("..").screenshot(path=str(evidence / f"control-{w}.png"))
            state = page.request.get(origin + "/api/workspace").json()
            assert state["voice"]["model"] == "gpt-live-1.2" and not state["voice"]["active"]
            assert state["calendar_extras"]["preferences"]["speech_eagerness"] == "medium"
            assert not calls and not errors and not console
            browser.close()
    finally:
        stop_fixture(process)
