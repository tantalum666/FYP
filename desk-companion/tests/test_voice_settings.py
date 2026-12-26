import pytest
from fastapi.testclient import TestClient
from desk.app import create_app
from desk.store import DomainError
from desk.voice_settings import (
    VoiceRegistration,
    VoiceSelection,
    VoiceSettings,
    selected_voice_payload,
)


def test_voice_choice_persists_without_changing_environment_or_credentials(tmp_path):
    runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    settings = runtime.voice.settings
    assert settings.current("marin")["voice"] == "marin"
    registration = VoiceRegistration(
        expected_version=1,
        id="voice_fixture",
        name="Alice fixture",
        description="A clear warm original adult voice.",
    )
    result = settings.register(registration, "register")
    assert settings.register(registration, "register") == result
    selected = VoiceSelection(
        expected_version=2,
        voice="voice_fixture",
        delivery="Natural Mandarin, Cantonese and English.",
    )
    first = settings.select(selected, "select")
    assert settings.select(selected, "select") == first
    restored = VoiceSettings(runtime.store).current("marin")
    assert restored["voice"] == "voice_fixture" and restored["version"] == 3
    assert restored["description"] == registration.description
    assert not (tmp_path / "service.env").exists()
    assert selected_voice_payload("voice_fixture") == {"id": "voice_fixture"}
    assert selected_voice_payload("gleam") == "gleam"
    with pytest.raises(DomainError):
        settings.select(VoiceSelection(expected_version=3, voice="voice_unknown"), "unknown")
    with pytest.raises(DomainError):
        settings.select(VoiceSelection(expected_version=1, voice="marin"), "stale")


def test_voice_preferences_require_owner_and_reject_mid_call_change(tmp_path):
    app = create_app(tmp_path, password="fixture", scheduler=False)
    client = TestClient(app, base_url="http://127.0.0.1:8831", client=("127.0.0.1", 50001))
    headers = {
        "Origin": "http://127.0.0.1:8831",
        "X-Desk-Request": "1",
        "X-Operation-Id": "select-voice",
    }
    assert client.get("/api/voice/settings").status_code == 401
    assert client.post("/api/session/connect", headers=headers, json={}).status_code == 200
    settings = client.get("/api/voice/settings").json()
    app.state.runtime.voice.active = True
    response = client.post(
        "/api/voice/settings",
        headers=headers,
        json={
            "expected_version": settings["version"],
            "voice": "gleam",
            "delivery": "Natural phrasing.",
        },
    )
    assert response.status_code == 409 and response.json()["error"]["code"] == "VOICE_BUSY"
    app.state.runtime.voice.active = False
    response = client.post(
        "/api/voice/settings",
        headers=headers,
        json={
            "expected_version": settings["version"],
            "voice": "gleam",
            "delivery": "Natural phrasing.",
        },
    )
    assert response.status_code == 200 and response.json()["voice"] == "gleam"
    assert client.get("/api/voice/settings/sample/unknown").status_code == 404
    with app.state.store.connection() as db:
        assert not db.execute("SELECT details FROM records WHERE action='voice_session'").fetchall()


def test_live_12_builtin_voices_can_be_selected_without_registering_a_custom_voice(tmp_path):
    runtime = create_app(tmp_path, password="fixture", scheduler=False).state.runtime
    settings = runtime.voice.settings
    options = {item["id"]: item for item in settings.current()["choices"]}
    new = ("bailin", "tanyang", "senda", "lino", "yaz", "orkun", "sandeul", "aabha", "yomna", "nader")
    for version, name in enumerate(new, start=1):
        assert not options[name]["custom"]
        assert options[name]["locale"] and options[name]["presentation"] in {"feminine", "masculine"}
        settings.select(VoiceSelection(expected_version=version, voice=name), f"choose-{name}")
        assert selected_voice_payload(settings.current()["voice"]) == name
    assert [options[v]["locale"] for v in ("bailin", "tanyang")] == ["zh", "zh"]
    with runtime.store.connection() as db:
        assert db.execute("select count(*) from assistant_custom_voices").fetchone()[0] == 0
        assert db.execute("select count(*) from records where action='voice_session'").fetchone()[0] == 0


def test_operator_greeting_survives_reselection_only_for_the_identical_voice_profile(tmp_path):
    import wave

    settings = create_app(tmp_path, password="fixture", scheduler=False).state.runtime.voice.settings
    settings.select(VoiceSelection(expected_version=1, voice="bailin", delivery="Soft"), "first")
    selected = settings.current()
    model = "gpt-live-1.2"
    path = settings.profile_wake_path(selected, "zh", model)
    path.parent.mkdir(exist_ok=True)
    pcm = b"\x00\x12" * 9000
    with wave.open(str(path), "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "NONE"))
        out.writeframes(pcm)
    path.chmod(0o600)
    settings.select(VoiceSelection(expected_version=2, voice="tanyang", delivery="Soft"), "other")
    assert settings.wake_audio(settings.current(), "zh", model) is None
    settings.select(VoiceSelection(expected_version=3, voice="bailin", delivery="Soft"), "back")
    again = settings.current()
    assert again["version"] != selected["version"]
    assert settings.wake_audio(again, "zh", model) == pcm
    assert settings.wake_audio(again, "en", model) is None
    assert settings.wake_audio(again, "zh", "gpt-live-1.1") is None
    for field in ("description", "delivery"):
        assert settings.wake_audio({**again, field: "Changed"}, "zh", model) is None
    path.chmod(0o644)
    assert settings.wake_audio(again, "zh", model) is None
    path.rename(settings.sample_path("bailin"))
    settings.sample_path("bailin").chmod(0o600)
    assert settings.wake_audio(again, "zh", model) is None
    assert settings.review_notice_audio(again, "zh", model) is None
    notice = settings.review_notice_path(again, "zh", model)
    settings.sample_path("bailin").rename(notice)
    assert settings.review_notice_audio(again, "zh", model) == pcm
    assert settings.wake_audio(again, "zh", model) is None
    assert settings.review_notice_audio(again, "en", model) is None
    assert settings.review_notice_audio({**again, "delivery": "Firm"}, "zh", model) is None
    notice.chmod(0o644)
    assert settings.review_notice_audio(again, "zh", model) is None
