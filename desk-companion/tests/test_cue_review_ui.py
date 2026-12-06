"""Desktop and narrow browser: home initiative cue → Conversation Sources.

Local fake initiative + fixture login. Not live mailbox or paid model.
Owned ports 5210 (Vite) and 8850 (API).
"""

import os
from pathlib import Path
import socket

import pytest

expect = pytest.importorskip("playwright.sync_api").expect

from ui_fixture_paths import CHROME, evidence_root, compiled_fixture, stop_fixture

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = evidence_root("2026-11-25-cue-review")
API_PORT = 8850
WEB_PORT = API_PORT


def free(port):
    with socket.socket() as sock:
        sock.settimeout(0.2)
        return sock.connect_ex(("127.0.0.1", port)) != 0


@pytest.fixture(scope="module")
def servers(tmp_path_factory):
    if not Path(CHROME).exists() or not free(API_PORT) or not free(WEB_PORT):
        pytest.skip("local Chrome or the cue-review ports are unavailable")
    runtime = tmp_path_factory.mktemp("cue-review-ui")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "backend")}
    seed = (
        "from desk.app import create_app\n"
        "from desk.text_ai import TextConfig\n"
        "from desk.tasks import TaskInput\n"
        "from desk.workspace_data import PreferencesUpdate, WorkspacePreferences\n"
        "from desk.initiative import Findings\n"
        f"app = create_app({str(runtime)!r}, development_origin='http://127.0.0.1:{WEB_PORT}', password='fixture', scheduler=False)\n"
        "r = app.state.runtime\n"
        "r.text_ai.config = TextConfig(provider='fake', background=True)\n"
        "r.data.update(PreferencesUpdate(expected_version=1, preferences=WorkspacePreferences(quiet_enabled=False)), 'prefs')\n"
        "r.memory.create('The fictional contract begins in January 2025.', 'fact')\n"
        "r.tasks.create(TaskInput(title='Check fictional contract dates', next_step='A draft says April 2024.'), 'task')\n"
        "def generate(system, context, schema, purpose, **kwargs):\n"
        "    refs = [s['ref'] for s in context['sources'] if s['kind'] in {'memory', 'task'}]\n"
        "    return Findings(findings=[{\n"
        "        'kind': 'conflict', 'importance': 'high',\n"
        "        'message_en': 'The contract dates differ between your saved note and the draft. Which is current?',\n"
        "        'message_zh': '保存的记录与草稿中的合同日期不同，哪一个是目前正确的？',\n"
        "        'source_refs': refs,\n"
        "    }])\n"
        "r.text_ai.generate = generate\n"
        "r.initiative.advance()\n"
        "import uvicorn\n"
        f"uvicorn.run(app, host='127.0.0.1', port={API_PORT}, log_level='warning')\n"
    )
    api = compiled_fixture(seed, ROOT, env, WEB_PORT)
    try:
        yield
    finally:
        stop_fixture(api)


def measure(page):
    return page.evaluate(
        """() => {
          const doc = document.documentElement;
          return { page: doc.scrollWidth - doc.clientWidth };
        }"""
    )


def test_home_cue_opens_conversation_sources_on_desktop_and_narrow(servers):
    from playwright.sync_api import sync_playwright

    EVIDENCE.mkdir(parents=True, exist_ok=True)
    origin = f"http://127.0.0.1:{WEB_PORT}"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=CHROME,
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"],
        )
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.goto(f"{origin}/?page=assistant", wait_until="domcontentloaded")
        login = page.request.post(
            f"{origin}/api/session",
            data='{"username":"owner","password":"fixture"}',
            headers={"Content-Type": "application/json", "X-Desk-Request": "1"},
        )
        assert login.ok, login.text()
        page.reload(wait_until="domcontentloaded")
        reminder = page.get_by_text("Reminder", exact=True)
        reminder.wait_for(timeout=30000)
        cue = page.get_by_label("Alice check-in")
        expect(cue).to_be_hidden()
        composer = page.get_by_role("textbox", name="Message the assistant")
        initial_position = composer.bounding_box()
        reminder.press("Enter")
        cue.wait_for(timeout=30000)
        assert composer.bounding_box() == initial_position
        reminder.press("Escape")
        expect(cue).to_be_hidden()
        expect(reminder).to_be_focused()
        reminder.click()
        expect(cue.get_by_role("button", name="Got it")).to_have_count(1, timeout=15000)
        cue.get_by_role("button", name="View in conversation").click()
        card = page.get_by_role("article", name="Proactive suggestion")
        card.wait_for(timeout=15000)
        assert "Sources" in card.inner_text()
        card.get_by_text("Sources").click()
        body = card.inner_text().lower()
        assert "contract" in body or "草稿" in card.inner_text()
        # Opening Conversation must not have dismissed the finding.
        expect(card.get_by_role("button", name="Got it")).to_have_count(1, timeout=15000)
        page.screenshot(path=str(EVIDENCE / "desktop-1440.png"), full_page=True)
        wide = measure(page)

        page.set_viewport_size({"width": 320, "height": 740})
        page.goto(f"{origin}/?page=assistant", wait_until="domcontentloaded")
        page.get_by_text("Reminder", exact=True).click()
        cue = page.get_by_label("Alice check-in")
        cue.wait_for(timeout=30000)
        cue.get_by_role("button", name="View in conversation").click()
        card = page.get_by_role("article", name="Proactive suggestion")
        card.wait_for()
        card.get_by_text("Sources").click()
        card.evaluate("node => node.scrollIntoView({block: 'center'})")
        page.screenshot(path=str(EVIDENCE / "narrow-320.png"), full_page=True)
        narrow = measure(page)
        browser.close()
    assert wide["page"] <= 1 and narrow["page"] <= 1
