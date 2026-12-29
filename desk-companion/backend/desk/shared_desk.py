"""Explicit single-owner HTTPS deployment. Never infer trust from a forwarded header."""

from dataclasses import dataclass
import hashlib
import os
import re
from urllib.parse import urlsplit

from starlette.responses import Response
from starlette.requests import Request

from .flight_booking import card_frame


def login_tag(token: str) -> str:
    """A non-authorizing client cache label, distinct from the stored session index."""
    return hashlib.sha256(b"alice/device-recovery/v1\0" + token.encode()).hexdigest()[:32]


def _origin(value):
    # Require browser-serialized origins only, with no credentials or path.
    parts = urlsplit(value)
    host = parts.hostname or ""
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?", host) or ".." in host:
        raise ValueError("Invalid HTTPS host")
    port = parts.port
    canonical = "https://" + host + (f":{port}" if port and port != 443 else "")
    if value != canonical or host in card_frame.LOOPBACK or host.endswith(".localhost"):
        raise ValueError("Specify a canonical public HTTPS origin")
    return value


@dataclass(frozen=True)
class SharedDesk:
    origin: str
    card: str | None
    native: bool

    @classmethod
    def configured(cls):
        if os.getenv("DESK_SHARED_SERVICE") != "1":
            return None
        origin = _origin(os.environ.get("DESK_PUBLIC_ORIGIN", ""))
        frame = os.getenv("DESK_TEST_CARD_ORIGIN", "")
        if frame == origin:
            raise ValueError("The payment origin must be separate")
        return cls(
            origin, _origin(frame) if frame else None, os.getenv("DESK_NATIVE_CLIENTS") == "1"
        )

    @property
    def origins(self):
        return {self.origin} | ({"capacitor://localhost"} if self.native else set())


class SharedBoundary:
    """Route by exact TLS authority for both HTTP and WebSocket connections.

    The payment service has only two static assets. It must never see the
    application router, a login page, a redirect or an authenticated socket.
    """

    def __init__(self, app, desk, dist):
        self.app, self.desk, self.dist = app, desk, dist

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        hosts = [v.decode("latin1") for k, v in scope["headers"] if k.lower() == b"host"]
        origins = [v.decode("latin1") for k, v in scope["headers"] if k.lower() == b"origin"]
        tls = scope.get("scheme") in {"https", "wss"}
        origin = "https://" + hosts[0] if tls and len(hosts) == 1 else ""
        allowed = len(origins) <= 1 and (not origins or origins[0] in self.desk.origins)
        if origin == self.desk.origin and allowed:
            if scope["path"] not in {"/" + card_frame.FRAME, "/" + card_frame.SCRIPT}:
                return await self.app(scope, receive, send)
        elif origin == self.desk.card and scope["type"] == "http":
            result = card_frame.hosted_response(Request(scope), self.dist, self.desk)
            return await result(scope, receive, send)
        if scope["type"] == "websocket":
            return await send({"type": "websocket.close", "code": 1008})
        return await Response(status_code=403 if origin == self.desk.origin else 404)(
            scope, receive, send
        )
