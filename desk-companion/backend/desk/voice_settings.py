"""Owner-selected Live voice; no credentials or business authority are changed."""

import hashlib
import json
import os
from pathlib import Path
import wave
from pydantic import Field
from .schemas import StrictModel
from .store import DomainError

# Voice options announced 18 Dec 2026. Locale describes the sound, not the
# language Alice must use. Keep all existing IDs and saved custom profiles.
LIVE_12_VOICES = {
    "bailin": ("zh", "feminine"),
    "tanyang": ("zh", "masculine"),
    "senda": ("es-ES", "feminine"),
    "lino": ("es-ES", "masculine"),
    "yaz": ("tr", "feminine"),
    "orkun": ("tr", "masculine"),
    "sandeul": ("ko", "masculine"),
    "aabha": ("en-IN", "feminine"),
    "yomna": ("ar-EG", "feminine"),
    "nader": ("ar-EG", "masculine"),
}
BUILTIN_VOICES = ("marin", "gleam", "willow", "quartz", "harema", "juni", *LIVE_12_VOICES)


class VoiceSelection(StrictModel):
    expected_version: int = Field(ge=1, strict=True)
    voice: str = Field(min_length=1, max_length=120)
    delivery: str = Field(default="", max_length=1600)


class VoiceRegistration(StrictModel):
    expected_version: int = Field(ge=1, strict=True)
    id: str = Field(pattern=r"^voice_[A-Za-z0-9_-]{1,100}$")
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(min_length=1, max_length=2000)


class VoiceSettings:
    def __init__(self, store):
        self.store = store
        with store.connection(write=True) as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS assistant_voice_settings(id INTEGER PRIMARY KEY CHECK(id=1),voice TEXT NOT NULL,delivery TEXT NOT NULL,version INTEGER NOT NULL)"
            )
            conn.execute("INSERT OR IGNORE INTO assistant_voice_settings VALUES(1,'','',1)")
            conn.execute(
                "CREATE TABLE IF NOT EXISTS assistant_custom_voices(id TEXT PRIMARY KEY,name TEXT NOT NULL,description TEXT NOT NULL)"
            )

    def current(self, default="marin"):
        with self.store.connection() as conn:
            state = dict(
                conn.execute(
                    "SELECT voice,delivery,version FROM assistant_voice_settings WHERE id=1"
                ).fetchone()
            )
            profiles = [
                dict(row)
                for row in conn.execute(
                    "SELECT id,name,description FROM assistant_custom_voices ORDER BY rowid"
                )
            ]
        state["voice"] = state["voice"] or default or "marin"
        state["choices"] = [
            {
                "id": name,
                "name": name.title(),
                "description": "",
                "custom": False,
                "preview": self.has_sample(name),
            }
            for name in BUILTIN_VOICES
        ]
        for choice in state["choices"]:
            if choice["id"] in LIVE_12_VOICES:
                choice["locale"], choice["presentation"] = LIVE_12_VOICES[choice["id"]]
        state["choices"] += [
            {
                **profile,
                "custom": True,
                "preview": self.has_sample(profile["id"]),
            }
            for profile in profiles
        ]
        state["description"] = next(
            (profile["description"] for profile in profiles if profile["id"] == state["voice"]), ""
        )
        return state

    def select(self, request, key):
        def apply(conn):
            row = conn.execute("SELECT version FROM assistant_voice_settings WHERE id=1").fetchone()
            if row[0] != request.expected_version:
                raise DomainError("VERSION_CONFLICT", 409)
            if (
                request.voice not in BUILTIN_VOICES
                and not conn.execute(
                    "SELECT 1 FROM assistant_custom_voices WHERE id=?", (request.voice,)
                ).fetchone()
            ):
                raise DomainError("VOICE_CHOICE_UNAVAILABLE", 422)
            conn.execute(
                "UPDATE assistant_voice_settings SET voice=?,delivery=?,version=version+1 WHERE id=1",
                (request.voice, request.delivery.strip()),
            )
            self.store.record(conn, "voice_settings_updated")
            return {
                "version": row[0] + 1,
                "voice": request.voice,
                "delivery": request.delivery.strip(),
            }

        return self.store.operation(key, {"type": "voice_selection", **request.model_dump()}, apply)

    def register(self, request, key):
        def apply(conn):
            version = conn.execute(
                "SELECT version FROM assistant_voice_settings WHERE id=1"
            ).fetchone()[0]
            if version != request.expected_version:
                raise DomainError("VERSION_CONFLICT", 409)
            existing = conn.execute(
                "SELECT name,description FROM assistant_custom_voices WHERE id=?", (request.id,)
            ).fetchone()
            if existing:
                if tuple(existing) != (request.name, request.description):
                    raise DomainError("VOICE_CHOICE_CONFLICT", 409)
                return {"version": version, "id": request.id}
            if conn.execute("SELECT COUNT(*) FROM assistant_custom_voices").fetchone()[0] >= 12:
                raise DomainError("VOICE_CHOICE_LIMIT", 409)
            conn.execute(
                "INSERT INTO assistant_custom_voices VALUES(?,?,?)",
                (request.id, request.name, request.description),
            )
            conn.execute("UPDATE assistant_voice_settings SET version=version+1 WHERE id=1")
            self.store.record(conn, "custom_voice_registered")
            return {"version": version + 1, "id": request.id}

        return self.store.operation(
            key, {"type": "voice_registration", **request.model_dump()}, apply
        )

    def sample_path(self, voice):
        return (
            Path(self.store.directory)
            / "voice-samples"
            / (hashlib.sha256(voice.encode()).hexdigest() + ".wav")
        )

    def wake_path(self, selected, language, model):
        # An optional, operator-provisioned fixed greeting only. It is separate
        # from voice previews and never populated from a user's conversation.
        key = "\0".join((selected["voice"], str(selected["version"]), language, model))
        return (Path(self.store.directory) / "voice-samples"
                / ("wake-" + hashlib.sha256(key.encode()).hexdigest() + ".wav"))

    def _profile_audio_path(self, selected, language, model, prefix):
        # A separately provisioned cue can survive switching away and back.
        # Never derive a cue from ordinary previews or replay another style.
        key = json.dumps([
            selected["voice"], selected["description"], selected["delivery"], language, model,
        ])
        return self.sample_path(selected["voice"]).with_name(
            prefix + hashlib.sha256(key.encode()).hexdigest() + ".wav"
        )

    def profile_wake_path(self, selected, language, model):
        return self._profile_audio_path(selected, language, model, "wake-profile-")

    def review_notice_path(self, selected, language, model):
        return self._profile_audio_path(selected, language, model, "review-notice-")

    def review_notice_audio(self, selected, language, model):
        # A fixed "please see the amount on the card" clip. Never cache a price.
        return self._read_audio(self.review_notice_path(selected, language, model), seconds=3)

    def wake_audio(self, selected, language, model):
        path = self.wake_path(selected, language, model)
        if not path.exists() and not path.is_symlink():
            path = self.profile_wake_path(selected, language, model)
        return self._read_audio(path, seconds=2)

    @staticmethod
    def _read_audio(path, *, seconds):
        try:
            if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
                return None
            info = path.stat()
            if info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 48000 * seconds + 4000:
                return None
            with wave.open(str(path), "rb") as source:
                length = source.getnframes()
                if (source.getnchannels() != 1 or source.getsampwidth() != 2
                        or source.getframerate() != 24000 or not 4800 <= length <= 24000 * seconds):
                    return None
                audio = source.readframes(length)
                return audio if len(audio) == 2 * length and any(audio) else None
        except (OSError, EOFError, ValueError, wave.Error):
            return None

    def has_sample(self, voice):
        path = self.sample_path(voice)
        return path.is_file() and not path.is_symlink() and path.stat().st_size <= 8_000_000


def selected_voice_payload(voice):
    return {"id": voice} if voice.startswith("voice_") else voice
