import importlib.util
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import httpx

from desk.app import create_app
from desk.flight_booking.nuitee_sandbox import credentials
from desk.vault import Vault
from session_protocol_fixture import install_session_protocol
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
    assert "生产密钥" in result["message"] and len(calls) == 2


def test_production_never_presents_a_sandbox_response_as_live(tmp_path, monkeypatch):
    c, runtime, _ = start(tmp_path, monkeypatch, production=True)

    def provider(request):
        assert request.headers["x-api-key"].startswith("prod_")
        return catalogue(request) if request.method == "GET" else rates(1200, sandbox=True)

    runtime.hotel_rates.transport = httpx.MockTransport(provider)
    result = send(c, "查香港真实酒店，4月19日至21日，一个成人，国籍代码HK", "hotel-false-environment")
    assert "环境无法核实" in result["message"] and "1,200" not in result["message"]


def test_hotel_quote_keeps_the_requested_environment_during_clarifications(tmp_path, monkeypatch):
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

    model.next_calls = [("hotel_rate_search", QUERY)]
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


def test_test_run_continues_the_exact_named_hotel_after_missing_live_access(tmp_path, monkeypatch):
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
    assert "生产密钥" in live["message"] and not received
    model_requests = len(model.requests)
    demo = send(client, "那我们走一遍测试", "same-stay-demo", live["conversation_id"])
    assert "沙盒酒店报价" in demo["message"] and "Fixture Harbour" in demo["message"]
    assert received == ["GET", "POST"] and len(model.requests) == model_requests

    # A short test instruction in a different conversation has no effect on this stay.
    send(client, "那我们走一遍测试", "different-chat")
    assert len(received) == 2
