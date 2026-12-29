"""Read a task while composing, without changing the draft's discussion."""

import os
from pathlib import Path
import socket

import pytest

from ui_fixture_paths import CHROME, compiled_fixture, stop_fixture


def test_phone_review_keeps_draft_and_declines_retargeting(tmp_path):
    ui = pytest.importorskip("playwright.sync_api")
    root = Path(__file__).resolve().parents[1]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    seed = (
        "import uvicorn\n"
        "from desk.app import create_app\n"
        "from desk.tasks import TaskInput, TaskStep\n"
        f"app=create_app({str(tmp_path)!r},password='fixture',scheduler=False,connector_configs=(),development_origin={base!r})\n"
        "app.state.runtime.tasks.create(TaskInput(title='Travel checklist',steps=[TaskStep(title='Check baggage')]), 'prep')\n"
        f"uvicorn.run(app,host='127.0.0.1',port={port},log_level='warning')"
    )
    server = compiled_fixture(seed, root, {**os.environ, "PYTHONPATH": str(root / "backend")}, port)
    try:
        with ui.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME, headless=True)
            context = browser.new_context(
                viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                service_workers="block",
            )
            response = context.request.post(
                base + "/api/session", data={"username": "owner", "password": "fixture"},
                headers={"X-Desk-Request": "1", "Origin": base},
            )
            assert response.ok
            page = context.new_page()
            sends = []
            page.on("request", lambda r: sends.append(r.method)
                    if r.method == "POST" and "/assistant/messages" in r.url else None)
            page.add_init_script('localStorage.setItem("desk.language","en")')
            page.goto(base + "/?surface=phone&page=assistant", wait_until="domcontentloaded")
            page.set_default_timeout(8000)

            def button(label):
                return page.get_by_role("button", name=label, exact=True)

            draft = "Plan my evening after the meeting."
            box = page.get_by_role("textbox", name="Message the assistant")
            box.fill(draft)
            box.blur()
            button("Travel checklist").tap()
            ui.expect(page.get_by_text("Check baggage", exact=True)).to_be_visible()
            button("Discuss with Alice").tap()
            ui.expect(page.get_by_text("Finish your message before changing the discussion.")).to_be_visible()
            page.get_by_text("Add a progress update", exact=True).tap()
            note = page.locator(".task-note-entry textarea")
            note.fill("Keep this step private.")
            button("Tasks").tap()
            ui.expect(note).to_have_value("Keep this step private.")
            button("Back to Alice").tap()
            button("Continue editing").tap()
            ui.expect(note).to_have_value("Keep this step private.")
            note.fill("")
            button("Back to Alice").tap()
            ui.expect(box).to_have_value(draft)

            # The heading must open the list, not the last selected row.
            page.locator(".alice-agenda-tasks .alice-agenda-heading").tap()
            ui.expect(button("All tasks")).to_have_count(0)
            ui.expect(button("Discuss with Alice")).to_have_count(0)
            ui.expect(page.locator(".phone-screen").get_by_text("Travel checklist", exact=True)).to_be_visible()
            button("Back to Alice").tap()
            ui.expect(box).to_have_value(draft)
            assert not sends
            browser.close()
    finally:
        stop_fixture(server)
