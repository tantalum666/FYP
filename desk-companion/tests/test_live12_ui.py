"""Live timing and preview controls on desktop and narrow Web clients."""

import os
from pathlib import Path
import socket
import wave

import pytest

from desk.store import Store
from desk.voice_settings import VoiceSettings
from ui_fixture_paths import CHROME, compiled_fixture, evidence_root, stop_fixture

ui = pytest.importorskip("playwright.sync_api")


def test_live_settings_round_trip_without_a_microphone_or_a_paid_session(tmp_path):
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
    samples = VoiceSettings(Store(tmp_path, password="fixture"))
    for name, frames in (("bailin", 12000), ("tanyang", 24000)):
        path = samples.sample_path(name)
        path.parent.mkdir(exist_ok=True)
        with wave.open(str(path), "wb") as sample:
            sample.setparams((1, 2, 24000, 0, "NONE", "NONE"))
            sample.writeframes(bytes(2 * frames))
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
            check_voice_preview(page, origin, evidence)
            assert not calls and not errors and not console
            browser.close()
    finally:
        stop_fixture(process)


def check_voice_preview(page, origin, evidence):
    page.goto(origin + "/?page=persona", wait_until="domcontentloaded")
    voice = page.locator(".voice-preferences select")
    ui.expect(voice).to_be_enabled()
    original = page.request.get(origin + "/api/voice/settings").json()
    assert original["voice"] == voice.input_value()
    preview = page.locator(".voice-preferences audio")
    for w, h, label, length in [
        (1267, 800, "Bailin · 普通话 · 女声", 0.5),
        (390, 844, "Tanyang · 普通话 · 男声", 1),
    ]:
        page.set_viewport_size({"width": w, "height": h})
        voice.select_option(label=label)
        ui.expect(preview).to_be_visible()
        page.wait_for_function(
            "duration => document.querySelector('.voice-preferences audio')?.duration === duration",
            arg=length, timeout=5000,
        )
        assert preview.evaluate("async el => { el.muted = true; await el.play(); return !el.paused }")
        assert page.request.get(origin + "/api/voice/settings").json() == original
        assert preview.evaluate("el => el.getBoundingClientRect().right <= innerWidth")
        assert voice.evaluate("el => el.getBoundingClientRect().right <= innerWidth")
        page.locator(".voice-preferences").screenshot(path=str(evidence / f"voice-{w}.png"))
    page.get_by_role("button", name="保存声音", exact=True).click()
    ui.expect(page.get_by_text("已保存，下次语音对话生效。", exact=True)).to_be_visible()
    page.reload(wait_until="domcontentloaded")
    ui.expect(voice).to_have_value("tanyang")
    changed = page.request.get(origin + "/api/voice/settings").json()
    assert changed["voice"] == "tanyang" and changed["version"] == original["version"] + 1
    assert changed["delivery"] == original["delivery"]
    assert not page.locator("vite-error-overlay").count()
