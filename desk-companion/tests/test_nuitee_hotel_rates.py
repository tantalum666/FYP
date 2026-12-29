import importlib.util
import asyncio
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import httpx
import pytest

from desk.app import create_app
from desk.flight_booking.nuitee_sandbox import credentials
from desk.vault import Vault
from session_protocol_fixture import install_session_protocol
from test_home_continuity import preferences
from test_market_flight_conversation import send
from test_nuitee_card import NOW


QUERY = {
    "city": "Hong Kong", "country": "HK", "adults": 1, "nationality": "HK",
    "checkin": "2030-04-19", "checkout": "2030-04-21",
}


def seal(directory, private, public=None):
    directory.mkdir(mode=0o700)
    data = {"private": private}
    if public:
        data["public"] = public
    target = directory / "account.sealed"
    target.write_text(Vault(directory).encrypt(json.dumps(data)))
    target.chmod(0o600)


def start(tmp_path, monkeypatch, *, production=False):
    if production:
        path = tmp_path / "live"
        seal(path, "prod_" + "x" * 18)
        monkeypatch.setenv("DESK_NUITEE_PRODUCTION_PROFILE", str(path.resolve()))
    else:
        monkeypatch.delenv("DESK_NUITEE_PRODUCTION_PROFILE", raising=False)
    path = tmp_path / "sandbox"
    seal(path, "sand_" + "y" * 18, "pk_test_" + "z" * 18)
    monkeypatch.setenv("DESK_NUITEE_SANDBOX_PROFILE", str(path.resolve()))
    app = create_app(tmp_path / "runtime", password="fixture", scheduler=False, clock=lambda: NOW)
    client = TestClient(app, headers={"X-Desk-Request": "1"})
    client.post("/api/session", json={"username": "owner", "password": "fixture"}).raise_for_status()
    runtime = app.state.runtime
    model = install_session_protocol(runtime)
    model.next_calls = [("hotel_rate_search", QUERY)]
    return client, runtime, model


def catalogue(request):
    assert request.url.params["countryCode"] == "HK" and request.url.params["cityName"] == "Hong Kong"
    return httpx.Response(200, json={"data": [
        {"id": "lp123", "name": "Fixture Harbour Hotel", "country": "hk"},
        {"id": "lp456", "name": "Another City", "country": "jp"},
    ]})


def rates(amount, *, sandbox=True):
    return httpx.Response(200, json={"sandbox": sandbox, "data": [
        {"hotelId": "lp123", "roomTypes": [
            {"offerRetailRate": {"currency": "HKD", "amount": amount + 200}},
            {"offerRetailRate": {"currency": "USD", "amount": 50}},
            {"offerRetailRate": {"currency": "HKD", "amount": amount}},
        ]},
        {"hotelId": "lp456", "roomTypes": [
            {"offerRetailRate": {"currency": "HKD", "amount": 2}},
        ]},
    ]})


def test_explicit_sandbox_prices_from_owner_chat(tmp_path, monkeypatch):
    c, runtime, model = start(tmp_path, monkeypatch)
    calls = []

    def provider(request):
        assert request.headers["x-api-key"].startswith("sand_")
        calls.append((request.method, request.url.path))
        if request.method == "GET":
            return catalogue(request)
        assert request.url.path == "/v3.0/hotels/rates"
        body = json.loads(request.content)
        assert body["hotelIds"] == ["lp123"]
        assert body["checkin"] == QUERY["checkin"] and body["checkout"] == QUERY["checkout"]
        assert body["guestNationality"] == "HK" and body["occupancies"] == [{"adults": 1}]
        return rates(1200)

    runtime.hotel_rates.transport = httpx.MockTransport(provider)
    result = send(c, "帮我查沙盒酒店，香港，4月19日至21日，一个成人，国籍代码HK", "hotel-test")
    assert "Nuitée 沙盒酒店报价" in result["message"] and "HK$1,200.00" in result["message"]
    assert "Another City" not in result["message"]
    assert calls == [("GET", "/v3.0/data/hotels"), ("POST", "/v3.0/hotels/rates")]
    assert model.creations  # same signed-in ordinary Alice entry and tool registry
    with runtime.store.connection() as db:
        assert not json.loads(db.execute(
            "SELECT arguments FROM tool_calls WHERE tool='hotel_rate_search'"
        ).fetchone()[0])
    result = send(c, "查香港真实酒店，4月19日至21日，一个成人，国籍代码HK", "hotel-live-missing")
    assert result["rate_issue"] == "HOTEL_PRODUCTION_KEY_REQUIRED" and len(calls) == 2
    assert "实时房价还没接通" in result["message"] and "生产密钥" not in result["message"]


def test_missing_sandbox_cannot_be_advertised_as_a_recovery_step(tmp_path, monkeypatch):
    client, runtime, model = start(tmp_path, monkeypatch)
    # A configured path by itself is insufficient after a profile has been removed.
    runtime.hotel_rates.profiles[True] = str(tmp_path / "missing")
    runtime.hotel_rates.transport = httpx.MockTransport(lambda request: pytest.fail("No hotel access"))
    model.next_calls = [("hotel_rate_search", {**QUERY, "environment": "production"})]
    reply = send(client, "帮我看看香港的酒店真实房价", "missing-accounts")
    assert reply["kind"] == "clarify" and "还没接通" in reply["message"]
    assert reply["rate_issue"] == "HOTEL_PRODUCTION_KEY_REQUIRED"
    assert "测试" not in reply["message"] and "扣款" in reply["message"]
    assert not reply.get("hotel_checkout")


def test_production_never_presents_a_sandbox_response_as_live(tmp_path, monkeypatch):
    c, runtime, _ = start(tmp_path, monkeypatch, production=True)

    def provider(request):
        assert request.headers["x-api-key"].startswith("prod_")
        return catalogue(request) if request.method == "GET" else rates(1200, sandbox=True)

    runtime.hotel_rates.transport = httpx.MockTransport(provider)
    result = send(c, "查香港真实酒店，4月19日至21日，一个成人，国籍代码HK", "hotel-false-environment")
    assert "环境无法核实" in result["message"] and "1,200" not in result["message"]


@pytest.mark.parametrize("suggestion", [None, "production"])
def test_hotel_quote_keeps_the_requested_environment_during_clarifications(tmp_path, monkeypatch, suggestion):
    client, runtime, model = start(tmp_path, monkeypatch, production=True)
    environments = []

    def provider(request):
        sandbox = request.headers["x-api-key"].startswith("sand_")
        environments.append(sandbox)
        return catalogue(request) if request.method == "GET" else rates(1200, sandbox=sandbox)

    runtime.hotel_rates.transport = httpx.MockTransport(provider)
    model.next_calls = []
    model.final = "想去哪个城市？"
    first = send(client, "帮我查沙盒酒店", "hotel-intro")
    chat = first["conversation_id"]
    model.final = "哪天入住和退房？几位成人，国籍代码是什么？"
    send(client, "香港", "hotel-city", chat)
    assert not environments

    model.next_calls = [("hotel_rate_search", {**QUERY, "environment": suggestion})]
    sandbox_result = send(
        client, "4月19日入住，21日退房，1位成人，国籍代码HK", "hotel-details", chat,
    )
    assert "Nuitée 沙盒酒店报价" in sandbox_result["message"]
    assert environments == [True, True]

    live_result = send(client, "Now show real hotel rates for the same stay.", "hotel-real", chat)
    assert "Nuitée 酒店查询报价" in live_result["message"]
    assert environments == [True, True, False, False]


def test_production_setup_keeps_the_key_encrypted(tmp_path, monkeypatch, capsys):
    name = Path(__file__).resolve().parents[1] / "scripts" / "configure_nuitee_sandbox.py"
    spec = importlib.util.spec_from_file_location("fixture_nuitee_enroll", name)
    enroll = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(enroll)
    path = (tmp_path / "new").resolve()
    key = "prod_" + "a" * 22
    monkeypatch.setattr(sys, "argv", ["configure", str(path), "--production"])
    monkeypatch.setattr(enroll, "getpass", lambda _: key)
    enroll.main()
    assert key not in (path / "account.sealed").read_text()
    assert key not in capsys.readouterr().out
    assert credentials(path, production=True) == {"private": key}
    assert credentials(path) is None


@pytest.mark.parametrize("retained", [False, True])
@pytest.mark.parametrize("suggested", [None, "production"])
def test_named_hotel_reply_keeps_explicit_test_mode(tmp_path, monkeypatch, retained, suggested):
    client, runtime, model = start(tmp_path, monkeypatch)
    if retained:
        preferences(client).raise_for_status()
    calls = []

    def supplier(request):
        assert request.headers["x-api-key"].startswith("sand_")
        calls.append(request.method)
        if request.method == "GET":
            assert request.url.params["cityName"] == "Guangzhou"
            assert request.url.params["hotelName"] == "Four Seasons"
            return httpx.Response(200, json={"data": [
                {"id": "lp123", "name": "Four Seasons Hotel Guangzhou", "country": "CN"},
            ]})
        assert json.loads(request.content)["guestNationality"] == "CN"
        return rates(1500)

    runtime.hotel_rates.transport = httpx.MockTransport(supplier)

    def message(words, key, chat=None):
        response = client.post(
            "/api/assistant/messages", headers={"X-Operation-Id": key},
            json={"message": words, "language": "zh", "continue_home": retained, "conversation_id": chat},
        )
        response.raise_for_status()
        return response.json()

    model.next_calls = []
    first = message("帮我订测试酒店", "intent")
    assert first["kind"] == "clarify" and "酒店沙盒" in first["message"]
    assert [step["tool"] for step in first["turn_work"]["steps"]] == ["local_hotel_request"]
    assert not calls and not model.requests
    if retained:
        runtime.voice.conversations.entries.clear()
    model.next_calls = [("hotel_rate_search", {
        **QUERY, "city": "Guangzhou", "country": "CN", "hotel_name": "Four Seasons", "nationality": "CN",
        "environment": suggested,
    })]
    result = message("广州四季酒店", "property-only", None if retained else first["conversation_id"])
    assert "Nuitée 沙盒酒店报价" in result["message"]
    assert "Four Seasons Hotel Guangzhou" in result["message"]
    assert calls == ["GET", "POST"]
    assert model.requests
    steps = {s["tool"]: s for s in result["turn_work"]["steps"]}
    assert steps["openai_sessions"]["model"] == runtime.text_ai.config.model
    assert "local_hotel_request" not in steps
    assert steps["nuitee_hotel_rates"]["outcome"] == "ok"
    model.next_calls = [("hotel_rate_search", {**QUERY, "environment": "sandbox"})]
    real = message("改查广州四季的真实酒店房价", "actual-prices", result["conversation_id"])
    assert real["rate_issue"] == "HOTEL_PRODUCTION_KEY_REQUIRED" and len(calls) == 2
    assert "实时房价还没接通" in real["message"] and "生产密钥" not in real["message"]


@pytest.mark.parametrize("request_test", ["那我们走一遍测试", "用测试卡", "use the sandbox"])
def test_test_run_continues_the_exact_named_hotel_after_missing_live_access(tmp_path, monkeypatch, request_test):
    client, runtime, model = start(tmp_path, monkeypatch)
    model.next_calls = [("hotel_rate_search", {**QUERY, "hotel_name": "Fixture Harbour"})]
    received = []

    def supplier(req):
        assert req.headers["x-api-key"].startswith("sand_")
        received.append(req.method)
        if req.method == "GET":
            assert req.url.params["hotelName"] == "Fixture Harbour"
            return catalogue(req)
        assert json.loads(req.content)["checkin"] == QUERY["checkin"]
        return rates(1200)

    runtime.hotel_rates.transport = httpx.MockTransport(supplier)
    live = send(client, "香港的 Fixture Harbour 酒店，19号入住21号离店，1位成人，国籍代码HK", "hotel")
    assert live["rate_issue"] == "HOTEL_PRODUCTION_KEY_REQUIRED" and not received
    assert "实时房价还没接通" in live["message"] and "走一遍测试" in live["message"]
    model_requests = len(model.requests)
    demo = send(client, request_test, "same-stay-demo", live["conversation_id"])
    assert "沙盒酒店报价" in demo["message"] and "Fixture Harbour" in demo["message"]
    assert received == ["GET", "POST"] and len(model.requests) == model_requests
    assert [step["tool"] for step in demo["turn_work"]["steps"]] == [
        "local_hotel_request", "nuitee_hotel_rates",
    ]

    # A short test instruction in a different conversation has no effect on this stay.
    send(client, "那我们走一遍测试", "different-chat")
    assert len(received) == 2


@pytest.mark.parametrize("words, environment", [
    ("真要下单先等等。香港那家的订房流程，咱们用假资料练一次。", "sandbox"),
    ("下个月16号住，18号退，后面的流程都演练，不要真实下单。", "sandbox"),
    ("这次请用假资料走一次，不进行真实支付。", "sandbox"),
    ("A practice run only, no real booking.", "sandbox"),
    ("报价呢，能在现在实际订得到的那种，我先看看。", "production"),
])
def test_model_supplies_hotel_mode_from_natural_language(tmp_path, monkeypatch, words, environment):
    client, runtime, model = start(tmp_path, monkeypatch, production=True)
    calls = []
    sandbox = environment == "sandbox"

    def supplier(request):
        assert request.headers["x-api-key"].startswith("sand_" if sandbox else "prod_")
        calls.append(request.method)
        return catalogue(request) if request.method == "GET" else rates(1200, sandbox=sandbox)

    def legacy_mode(*args):
        pytest.fail("A typed provider result must not be reclassified by text matching")

    from desk import hotel_rates

    monkeypatch.setattr(hotel_rates, "_sandbox_for_turn", legacy_mode)
    runtime.hotel_rates.transport = httpx.MockTransport(supplier)
    model.next_calls = [("hotel_rate_search", {**QUERY, "environment": environment})]
    result = send(client, words, "natural-language")
    assert ("沙盒酒店报价" if sandbox else "Nuitée 酒店查询报价") in result["message"]
    assert calls == ["GET", "POST"] and model.creations
    function = next(tool for tool in model.creations[0]["agent"]["tools"]
                    if tool.get("name") == "hotel_rate_search")
    assert function["parameters"]["properties"]["environment"]["anyOf"][0]["enum"] == [
        "sandbox", "production",
    ]


def test_structured_test_mode_carries_to_the_next_query_without_repeating_it(tmp_path, monkeypatch):
    client, runtime, model = start(tmp_path, monkeypatch, production=True)
    calls = []

    def supplier(request):
        sandbox = request.headers["x-api-key"].startswith("sand_")
        calls.append(sandbox)
        return catalogue(request) if request.method == "GET" else rates(1200, sandbox=sandbox)

    runtime.hotel_rates.transport = httpx.MockTransport(supplier)
    model.next_calls = [("hotel_rate_search", {**QUERY, "environment": "sandbox"})]
    start_test = send(client, "只拿虚拟订单练一遍，细节就按之前说的。", "natural-language-test")
    model.next_calls = [("hotel_rate_search", {**QUERY, "checkin": "2030-04-20"})]
    follow = send(client, "还是同一个地方，改成四月二十号入住。", "change-date", start_test["conversation_id"])
    assert "2030-04-20" in follow["message"]
    assert "沙盒酒店报价" in follow["message"] and calls == [True] * 4
    model.next_calls = [("hotel_rate_search", {**QUERY, "checkin": "2030-04-20", "environment": "production"})]
    real = send(client, "现在要看能订得到的价钱了。", "explicit-switch", follow["conversation_id"])
    assert "Nuitée 酒店查询报价" in real["message"] and calls == [True] * 4 + [False] * 2


def test_hotel_details_use_connect_unless_the_owner_names_a_website(tmp_path, monkeypatch):
    c, runtime, model = start(tmp_path, monkeypatch)
    runtime.jobs.computer_use.enabled = True
    model.next_calls = []
    model.final = "你打算哪天入住、哪天退房？"
    first = send(c, "帮我订广州的W酒店", "hotel-w")
    names = set(t["name"] for t in model.creations[-1]["agent"]["tools"])
    assert "hotel_rate_search" in names and "browser_research_draft" not in names
    send(c, "19号入住，21号离店，一位成人，中国国籍", "hotel-dates", first["conversation_id"])
    names = set(t["name"] for t in model.creations[-1]["agent"]["tools"])
    assert "hotel_rate_search" in names and "browser_research_draft" not in names
    send(c, "请打开万豪官网查广州W酒店", "explicit-site", first["conversation_id"])
    names = set(t["name"] for t in model.creations[-1]["agent"]["tools"])
    assert "browser_research_draft" in names


@pytest.mark.parametrize("sandbox", [False, True])
def test_voice_hotel_uses_the_same_connector_instead_of_opening_a_browser(tmp_path, monkeypatch, sandbox):
    from desk.app import COOKIE
    from desk.openai_live import OPENAI_LIVE_ENDPOINT
    from desk.voice import VoiceConfig
    from voice_fixtures import Provider, Socket

    c, runtime, _ = start(tmp_path, monkeypatch)
    query = {**QUERY, "city": "Guangzhou", "country": "CN", "hotel_name": "W Guangzhou",
             "nationality": "CN", "environment": "sandbox" if sandbox else "production"}
    calls = []

    def supplier(request):
        calls.append(request.method)
        if request.method == "GET":
            assert request.url.params["hotelName"] == "W Guangzhou"
            return httpx.Response(200, json={"data":[{"id":"lp123","name":"W Guangzhou","country":"CN"}]})
        p = rates(1300).json()
        p["data"][0]["roomTypes"][-1]["offerId"] = "test-room"
        return httpx.Response(200, json=p)

    runtime.hotel_rates.transport = httpx.MockTransport(supplier)
    runtime.jobs.computer_use.enabled = True
    service = runtime.voice
    service.config = VoiceConfig("openai_live", OPENAI_LIVE_ENDPOINT, "gpt-live-1.2", "fixture", "marin")

    async def play_turn():
        class Live(Provider):
            async def send(self, raw):
                event = json.loads(raw)
                self.sent.append(event)
                if event["type"] == "session.start":
                    self.queue.put_nowait({"type": "session.started"})
                if event["type"] == "session.close":
                    self.queue.put_nowait({"type": "session.closed", "usage": {"seconds": 2}})

        provider = Live()

        def speak():
            words = "帮我查广州W酒店，19号到21号，一个人，中国国籍"
            if sandbox:
                words += "，我想用测试酒店。"
            provider.queue.put_nowait({"type": "session.input_transcript.delta", "delta": words,
                                       "start_ms":100, "end_ms":1200})
            def event(body):
                provider.queue.put_nowait({"type":"response.event", "delegation_id":"dlg", "event":body})
            event({"type":"response.created", "response":{"id":"quote-1"}})
            for name, identity, args in (
                ("browser_research_draft", "browser", {"title":"W Guangzhou",
                 "goal":"Check room rates", "start_url":"https://example.com"}),
                ("hotel_rate_search", "rates", query),
            ):
                event({"type":"response.function_call_arguments.done", "name":name,
                       "arguments":json.dumps(args), "call_id":identity, "response_id":"quote-1"})
            event({"type":"response.completed", "response":{"id":"quote-1","status":"completed",
                   "usage":{"input_tokens":1,"output_tokens":1}}})

        class Browser(Socket):
            async def send_json(self, event):
                await super().send_json(event)
                if event["type"] == "hotel_checkout":
                    self.queue.put_nowait({"type":"stop"})

        browser = Browser(when_ready=speak)
        service.connector = lambda *args, **kwargs: provider
        who = {"kind": "owner", "session": c.cookies[COOKIE]}
        principal = service.consume(service.ticket(who)["ticket"])
        await asyncio.wait_for(service.run(browser, principal, "zh"), timeout=7)
        card, = [event for event in browser.messages if event["type"] == "hotel_checkout"]
        intake, = [event for event in browser.messages if event["type"] == "transcript"]
        assert card["caption_group"] == intake["caption_group"]
        assert all(event["type"] != "proposal" for event in browser.messages)
        assert ("沙盒酒店报价" if sandbox else "实时房价还没接通") in card["message"]
        assert card.get("rate_issue") == (None if sandbox else "HOTEL_PRODUCTION_KEY_REQUIRED")
        assert "生产密钥" not in card["message"]
        assert bool(card.get("hotel_checkout")) == sandbox

    asyncio.run(play_turn())
    assert calls == (["GET", "POST"] if sandbox else [])
    with runtime.store.connection() as db:
        assert db.execute("SELECT outcome FROM tool_calls WHERE tool='browser_research_draft'").fetchone()[0] == "HOTEL_USE_NUITEE"
