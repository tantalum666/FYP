"""Ephemeral owner-authorized PCM channel for Alice keyword detection on the service.

No provider access, transcript, recording or business action exists here.
"""

import asyncio
import base64
import contextlib
import hashlib
import importlib.util
import json
import os
import secrets
import sys
import threading
import time
from array import array
from pathlib import Path

from fastapi import APIRouter, Depends, Header, Request, WebSocket
from starlette.websockets import WebSocketDisconnect

from .agents.wake import WakeDetector
from .store import DomainError

PREROLL_MS = 2000


class WakeListening:
    def __init__(self, runtime):
        self.runtime = runtime
        self.directory = Path(
            os.environ.get("DESK_WAKE_MODEL_DIR", runtime.store.directory / "models/wake")
        )
        self.enabled = os.environ.get("DESK_WAKE_ENABLED") == "1"
        self.lock = getattr(runtime.voice, "lock", None) or threading.Lock()
        self.tickets = {}
        self.active = None
        # In a shared service only Live claims the global call slot. Each
        # authenticated device has its own detector stream and session lease.
        self.listeners = {}
        self.detector_factory = WakeDetector.factory(self.directory, phrase="alice")
        self._engine_lock = threading.Lock()

    def _local(self, operation, *args):
        # Cancelling to_thread does not interrupt a native decode. A new
        # socket must wait for that call before using the same engines.
        with self._engine_lock:
            return operation(*args)

    def available(self):
        if not self.enabled or importlib.util.find_spec("sherpa_onnx") is None:
            return False
        manifest = Path(__file__).resolve().parents[2] / "config/wake-model.json"
        return all(
            (self.directory / name).is_file() for name in json.loads(manifest.read_text())["files"]
        )

    def snapshot(self):
        available = self.available()
        return {
            "available": available,
            "word": "Alice",
            "active": self.active is not None or bool(self.listeners),
            **({"shared": True} if self.shared else {}),
            "reason": None if available else "not_configured",
        }

    @property
    def shared(self):
        return bool(getattr(self.runtime, "shared_desk", None))

    def _occupied(self, principal):
        if not self.shared:
            return self.active is not None
        session = hashlib.sha256(principal["session"].encode()).digest()
        return len(self.listeners) >= 3 or session in self.listeners.values()

    def ticket(self, principal, *, share_audio=False):
        if principal.get("kind") != "owner":
            raise DomainError("OWNER_REQUIRED", 403)
        if self.shared and (
            share_audio is not True
            or not self.runtime.store.session_valid(principal.get("session"))
        ):
            raise DomainError("WAKE_SHARING_REQUIRED", 403)
        if not self.available():
            raise DomainError("WAKE_NOT_CONFIGURED", 409)
        with self.lock:
            self.tickets = {
                key: value for key, value in self.tickets.items() if value[0] > time.monotonic()
            }
            if self._occupied(principal) or self.runtime.voice.active or len(self.tickets) >= 10:
                raise DomainError("VOICE_BUSY", 409)
            value = secrets.token_urlsafe(32)
            self.tickets[hashlib.sha256(value.encode()).hexdigest()] = (
                time.monotonic() + 30,
                principal,
            )
        return {"ticket": value, "expires_in": 30}

    def consume(self, value):
        with self.lock:
            saved = self.tickets.pop(hashlib.sha256(str(value).encode()).hexdigest(), None)
            if (
                not saved
                or saved[0] <= time.monotonic()
                or self._occupied(saved[1])
                or self.runtime.voice.active
            ):
                raise DomainError("VOICE_TICKET_EXPIRED", 403)
            if not self.runtime.store.session_valid(saved[1].get("session")):
                raise DomainError("VOICE_TICKET_EXPIRED", 403)
            lease = secrets.token_hex(12)
            if self.shared:
                self.listeners[lease] = hashlib.sha256(saved[1]["session"].encode()).digest()
            else:
                self.active = lease
            return lease, saved[1]

    def _handoff(self, principal, language):
        """Reuse the authenticated wake socket after detection, never during idle."""
        voice = self.runtime.voice
        if (
            not self.shared
            or language not in ("en", "zh")
            or voice.config.provider != "openai_live"
        ):
            return {}
        if not self.runtime.store.session_valid(principal.get("session")):
            return {}
        settings = voice.settings.current(voice.config.voice)
        cue = voice.settings.wake_audio(settings, language, voice.config.model)
        # Same single-use ticket, session checks, expiry and call lock as
        # POST /voice/tickets. Only the normal voice handshake can spend it.
        try:
            ticket = voice.ticket(principal, from_wake=True)["ticket"]
            return {
                "voice_ticket": ticket,
                **({"cue": base64.b64encode(cue).decode()} if cue else {}),
            }
        except DomainError as error:
            if error.code == "VOICE_BUSY":
                return None
            raise

    async def listen(self, socket, lease, principal, *, language=None):
        started = time.monotonic()
        total = 0
        try:
            detector = await asyncio.to_thread(self._local, self.detector_factory)
            if not self.runtime.store.session_valid(principal.get("session")):
                return
            await socket.send_json({"type": "ready", "word": "Alice", "preroll_ms": PREROLL_MS})
            while self.runtime.store.session_valid(principal.get("session")):
                try:
                    message = await asyncio.wait_for(socket.receive(), timeout=1)
                except TimeoutError:
                    continue
                if message["type"] == "websocket.disconnect":
                    break
                chunk = message.get("bytes")
                if chunk is None:
                    if message.get("text") == '{"type":"stop"}':
                        break
                    raise DomainError("INVALID_AUDIO", 422)
                if not chunk or len(chunk) > 6400 or len(chunk) % 2:
                    raise DomainError("INVALID_AUDIO", 422)
                total += len(chunk)
                if total > PREROLL_MS * 32 + (time.monotonic() - started + 1) * 32000 * 1.3:
                    raise DomainError("AUDIO_RATE_LIMIT", 429)
                if self.shared and self.runtime.voice.active:
                    detector = None
                    continue
                if detector is None:
                    detector = await asyncio.to_thread(self._local, self.detector_factory)
                values = array("h", chunk)
                if sys.byteorder != "little":
                    values.byteswap()
                word = await asyncio.to_thread(
                    self._local, detector.accept, [value / 32768 for value in values]
                )
                if word and not self.runtime.voice.active:
                    handoff = await asyncio.to_thread(self._handoff, principal, language)
                    if handoff is None:
                        # A peer has already received the greeting. A fresh
                        # detection is required after its call, even if it drops.
                        detector = None
                        continue
                    if self.runtime.store.session_valid(principal.get("session")):
                        await socket.send_json({"type": "wake", "word": "Alice", **handoff})
                    break
        except (DomainError, ValueError, OSError, RuntimeError, ImportError, WebSocketDisconnect):
            with contextlib.suppress(Exception):
                await socket.send_json({"type": "error", "code": "WAKE_UNAVAILABLE"})
        finally:
            with self.lock:
                self.listeners.pop(lease, None)
                if self.active == lease:
                    self.active = None
            with contextlib.suppress(Exception):
                await socket.close()


def wake_routes(runtime, owner, allowed_origins):
    router = APIRouter(prefix="/api")

    @router.post("/wake/tickets")
    def ticket(
        request: Request, principal=Depends(owner), x_desk_wake_audio: str = Header(default="")
    ):
        return runtime.wake.ticket(
            {**principal, "session": request.cookies.get("desk_companion_session")},
            share_audio=x_desk_wake_audio == "this-page",
        )

    @router.websocket("/wake/ws")
    async def socket(ws: WebSocket):
        if ws.headers.get("origin") not in allowed_origins:
            await ws.close(code=1008)
            return
        await ws.accept()
        try:
            raw = await asyncio.wait_for(ws.receive_text(), timeout=5)
            if len(raw) > 2000:
                raise ValueError()
            first = json.loads(raw)
            if not isinstance(first, dict):
                raise ValueError()
            lease, principal = runtime.wake.consume(first.get("ticket", ""))
        except (DomainError, ValueError, TimeoutError, WebSocketDisconnect):
            with contextlib.suppress(Exception):
                await ws.close(code=1008)
            return
        await runtime.wake.listen(ws, lease, principal, language=first.get("handoff_language"))

    return router
