"""Bounded provider responses and pre-dispatch authorization fencing."""

import json
import time
from contextvars import ContextVar
import httpx
from .store import DomainError

TEXT_RESPONSE_BYTES = 128 * 1024
TEXT_RESPONSE_DEADLINE = 30.0
TEXT_NETWORK_TIMEOUT = 5.0

# Per-call/thread/task scope, never a model argument or persistent authority.
_DISPATCH_CHECKPOINT = ContextVar("desk_text_dispatch_checkpoint", default=None)


class TextDispatchRefused(DomainError):
    """Known local denial before transport; distinct from an uncertain sent call."""


def _request_checkpoint(_request):
    checkpoint = _DISPATCH_CHECKPOINT.get()
    if checkpoint is not None:
        checkpoint(_request)


def bounded_json_post(client, endpoint, *, headers, json_body, clock=None):
    return bounded_json_request(
        client, "POST", endpoint, headers=headers, json_body=json_body, clock=clock
    )


def bounded_json_request(
    client,
    method,
    endpoint,
    *,
    headers,
    json_body=None,
    form_body=None,
    params=None,
    clock=None,
    deadline=None,
    max_bytes=TEXT_RESPONSE_BYTES,
    allow_empty=False,
    single_mcp_event=False,
):
    """Bound raw response storage and check elapsed time between network chunks.

    Phase inactivity timeout is enforced by HTTPX. This is not an OS-level
    hard deadline: header parsing/blocked system calls cannot be interrupted here.
    Never buffer/decompress an arbitrary provider body before checking its size.
    """
    clock = clock or time.monotonic
    deadline = deadline if deadline is not None else clock() + TEXT_RESPONSE_DEADLINE
    with client.stream(
        method,
        endpoint,
        headers={**headers, "Accept-Encoding": "identity"},
        json=json_body,
        data=form_body,
        params=params,
    ) as response:
        if not response.is_success:
            max_bytes = min(max_bytes, 4096)
            deadline = min(deadline, clock() + 3)
        if response.headers.get("content-encoding", "identity").lower() != "identity":
            raise ValueError("Compressed provider response is not admitted")
        length = response.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > max_bytes):
            raise ValueError("Provider response exceeds limit")
        body = bytearray()
        if clock() > deadline:
            raise ValueError("Provider response deadline exceeded")
        # No chunk_size: accumulating a large fixed chunk would hide tiny trickle
        # reads from the deadline check. Each raw transport chunk is checked.
        # MockTransport may supply a deliberately preloaded Response(json=...).
        # Production network responses remain unconsumed here; apply the same
        # byte/deadline checks to both paths without rereading a consumed stream.
        chunks = [response.content] if response.is_stream_consumed else response.iter_raw()
        for chunk in chunks:
            if clock() > deadline or len(body) + len(chunk) > max_bytes:
                raise ValueError("Provider response exceeds budget")
            body.extend(chunk)
        if clock() > deadline:
            raise ValueError("Provider response deadline exceeded")
        if not response.is_success:
            # Preserve just the bounded error payload. Session admission needs the
            # provider's spend_control rejection even for a chunked HTTP 400.
            httpx.Response(response.status_code, content=bytes(body), headers=response.headers,
                           request=response.request, extensions=response.extensions).raise_for_status()
    if not body and allow_empty:
        return {}
    try:
        if single_mcp_event and response.headers.get("content-type","").partition(";")[0].strip() == "text/event-stream":
            # Stateless MCP servers can return a single bounded JSON-RPC event.
            # Reject a partial frame or extra responses rather than guessing a result.
            stream = bytes(body).replace(b"\r\n", b"\n")
            frames = [part for part in stream.split(b"\n\n") if part.strip()]
            if not stream.endswith(b"\n\n") or len(frames) != 1:
                raise ValueError("Expected one complete MCP event")
            body = b"\n".join(line[5:].lstrip(b" ") for line in frames[0].splitlines() if line.startswith(b"data:"))
        value = json.loads(bytes(body))
        pending = [(value, 0)]
        while pending:
            item, depth = pending.pop()
            if depth > 64:
                raise ValueError("Provider JSON structure exceeds parser limits")
            if isinstance(item, dict):
                pending.extend((child, depth + 1) for child in item.values())
            elif isinstance(item, list):
                pending.extend((child, depth + 1) for child in item)
        return value
    except RecursionError:
        raise ValueError("Provider JSON structure exceeds parser limits") from None
