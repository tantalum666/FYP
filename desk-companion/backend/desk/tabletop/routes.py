"""Authenticated, transient recognition on the connected desk."""

import asyncio
import hashlib
import json
from pathlib import Path

from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from ..store import DomainError

MAX_BODY_BYTES = 4_000_000
PACKAGE = Path(__file__).parent


async def read_payload(request, limit):
    body = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(body) + len(chunk) > limit:
                    raise DomainError("DESK_VISION_FRAME_TOO_LARGE", 413)
                body.extend(chunk)
    except TimeoutError as exc:
        raise DomainError("DESK_VISION_FRAME_TIMEOUT", 408) from exc
    try:
        payload = json.loads(body)
        if not isinstance(payload, dict):
            raise ValueError("Expected a frame")
    except (ValueError, RecursionError) as exc:
        raise DomainError("DESK_VISION_INVALID_FRAME", 400) from exc
    return payload


def tabletop_routes(directory, authenticated):
    router = APIRouter(prefix="/api/desk-vision", dependencies=[Depends(authenticated)])
    slot = asyncio.Lock()
    model_path = Path(directory) / "models" / "yolox_s.onnx"
    expected_hash = json.loads((PACKAGE / "model-source.json").read_text())["sha256"]
    model_stamp = None
    detector = None

    def analyze(payload):
        nonlocal model_stamp, detector
        try:
            import cv2
            from .frames import analyze_frame
            from .obstacles import ObstacleDetector
        except (ImportError, OSError) as exc:
            raise DomainError("DESK_VISION_UNAVAILABLE", 503) from exc

        if payload.get("detect_objects", True):
            try:
                stat = model_path.stat()
                stamp = (stat.st_ino, stat.st_size, stat.st_mtime_ns)
            except FileNotFoundError:
                stamp = None
            if stamp != model_stamp:
                model_stamp, detector = stamp, None
                if stamp is not None:
                    try:
                        with model_path.open("rb") as source:
                            if hashlib.file_digest(source, "sha256").hexdigest() == expected_hash:
                                detector = ObstacleDetector(model_path)
                    except (OSError, cv2.error):
                        pass  # Marker tracking still works without semantic recognition.
        try:
            return analyze_frame(payload, detector)
        except (ValueError, KeyError, TypeError, OverflowError, cv2.error) as exc:
            raise DomainError("DESK_VISION_INVALID_FRAME", 400) from exc

    @router.get("/layout")
    def layout():
        return json.loads((PACKAGE / "layout.json").read_text())

    @router.post("/layout/validate")
    async def validate(request: Request):
        payload = await read_payload(request, 8192)
        try:
            import cv2
            from .markers import validate_layout
        except (ImportError, OSError) as exc:
            raise DomainError("DESK_VISION_UNAVAILABLE", 503) from exc
        try:
            validate_layout(payload)
        except (KeyError, ValueError, TypeError, OverflowError, cv2.error) as exc:
            raise DomainError("DESK_VISION_INVALID_LAYOUT", 422) from exc
        return {"valid": True}

    @router.post("/frame")
    async def frame(request: Request):
        if slot.locked():
            raise DomainError("DESK_VISION_BUSY", 429)
        async with slot:
            payload = await read_payload(request, MAX_BODY_BYTES)
            return await run_in_threadpool(analyze, payload)

    return router
