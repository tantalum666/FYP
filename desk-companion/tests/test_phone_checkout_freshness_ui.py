"""A slow healthy workspace poll must not hide an issued ticket or announce disconnection."""

import os
from pathlib import Path
import socket

import pytest

from ui_fixture_paths import CHROME, compiled_fixture, stop_fixture


def test_slow_poll_preserves_phone_ticket_but_lost_connection_hides_it(tmp_path):
    browser_api = pytest.importorskip("playwright.sync_api")
    root = Path(__file__).resolve().parents[1]
    if not Path(CHROME).is_file() or not (root / "frontend/dist/index.html").is_file():
        pytest.skip("local compiled frontend and Chrome required")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    seed = (
        "from desk.app import create_app\nimport uvicorn\n"
        f"app=create_app({str(tmp_path)!r},password='fixture',scheduler=False,connector_configs=(),development_origin={base!r})\n"
        f"uvicorn.run(app,host='127.0.0.1',port={port},log_level='warning')"
    )
    env = {**os.environ, "PYTHONPATH": str(root / "backend")}
    server = compiled_fixture(seed, root, env, port)
    fare = {
        "number": 1,
        "outbound": [
            {
                "origin": "HKG",
                "destination": "NRT",
                "flight": "ND123",
                "departs": "2030-03-04T10:00",
                "arrives": "2030-03-04T15:00",
            }
        ],
        "inbound": [],
        "currency": "HKD",
        "total_minor": 10000,
        "fare_minor": 10000,
        "payable": True,
        "checked_bags": 1,
        "checked_bag_kg": 23,
    }
    receipt = {
        "id": "test-owned-ticket",
        "version": 3,
        "state": "completed",
        "settlement": "agency_sandbox",
        "provider": "nuitee_sandbox",
        "connected": True,
        "selected": 1,
        "choices": [fare],
        "receipt": {
            "pnr": "XYZ123",
            "ticket_numbers": ["9990000000001"],
            "charged_minor": 10000,
            "currency": "HKD",
        },
    }
    try:
        with browser_api.sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=CHROME, headless=True)
            context = browser.new_context(
                viewport={"width": 390, "height": 844}, service_workers="block"
            )
            response = context.request.post(
                base + "/api/session",
                data={"username": "owner", "password": "fixture"},
                headers={"X-Desk-Request": "1", "Origin": base},
            )
            assert response.ok
            page = context.new_page()
            page.add_init_script("""sessionStorage.setItem("desk-owner-flight-review",JSON.stringify({id:"test-owned-ticket",chat:"one-owner-chat"}));
                localStorage.setItem("desk.language","en");const real=window.fetch.bind(window);
                window.fetch=async(input,options)=>{
                  if(window.holdSnapshot && String(input).endsWith('/api/workspace')){
                    document.documentElement.dataset.waitingSnapshot="yes";await new Promise(resolve=>window.releaseSnapshot=resolve);
                  }
                  return real(input,options);
                };""")
            page.route(
                "**/api/assistant/flight-checkouts/test-owned-ticket?*",
                lambda route: route.fulfill(json=receipt),
            )
            page.goto(
                base + "/?surface=phone&page=assistant&conversation=open",
                wait_until="domcontentloaded",
            )
            ticket = page.get_by_text("9990000000001", exact=True)
            browser_api.expect(ticket).to_be_visible(timeout=20000)
            page.evaluate("""() => { window.holdSnapshot=true;window.lostTicket=false;window.offlineLabels=[];
                new MutationObserver(()=>{if(!document.querySelector('.issued-test-ticket'))window.lostTicket=true;
                let t=document.querySelector('.alice-home-identity [role=status]')?.innerText;
                if(t && /offline/i.test(t))window.offlineLabels.push(t);}).observe(document.body,{subtree:true,childList:true,characterData:true});}""")
            browser_api.expect(page.locator("html")).to_have_attribute("data-waiting-snapshot", "yes", timeout=10000)
            page.wait_for_timeout(3300)
            assert page.evaluate("!window.lostTicket && window.offlineLabels.length===0")
            browser_api.expect(ticket).to_be_visible()
            page.evaluate("window.holdSnapshot=false;window.releaseSnapshot()")
            context.set_offline(True)
            browser_api.expect(ticket).to_have_count(0, timeout=10000)
            browser.close()
    finally:
        stop_fixture(server)
