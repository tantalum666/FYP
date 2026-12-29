"""A late or paginated final answer never authorizes another input or business call."""

import httpx
import pytest

from test_official_text_sessions import desk, send  # noqa: F401


@pytest.mark.parametrize("delayed", [True, False])
def test_recover_missing_output_without_resending(desk, delayed):  # noqa: F811
    runtime, client, provider = desk
    reads = []
    provider.next_calls = [("owner_clock", {})]
    provider.final = "The meeting starts at noon."
    historical = {
        "id": "a1",
        "turn_id": "turn_1",
        "type": "function_call",
        "name": "task_create_draft",
        "arguments": {"title": "Never run"},
    }

    def transport(req):
        if req.url.path.endswith("/items"):
            reads.append((req.url.path, req.url.params.get("after")))
            if len(reads) == 1:
                return httpx.Response(
                    200,
                    json={
                        "data": [] if delayed else [historical],
                        "has_more": not delayed,
                        "last_id": "a1",
                    },
                )
            assert req.url.path.endswith("/turns/turn_1/items")
            if not delayed and len(reads) == 2:
                return httpx.Response(
                    200, json={"data": [historical], "has_more": True, "last_id": "a1"}
                )
            assert delayed or reads[-1][1] == "a1"
        return provider(req)

    runtime.text_ai.transport = httpx.MockTransport(transport)
    reply = send(client, "once").json()
    assert reply["message"] == provider.final
    count = 2 if delayed else 3
    assert len(reads) == count and len(provider.creations) == len(provider.functions) == 1
    assert not provider.followups and not runtime.assistant.proposals()
    assert send(client, "once").json()["message"] == provider.final
    assert len(reads) == count


@pytest.mark.parametrize("fault", ["cursor_cycle", "wrong_session", "other_agent", "revoked"])
def test_incomplete_output_cannot_be_substituted_or_leak(desk, fault):  # noqa: F811
    runtime, client, provider = desk
    reads = []

    def transport(req):
        result = provider(req)
        if not req.url.path.endswith("/items"):
            return result
        reads.append(req.url.path)
        if fault == "revoked" and len(reads) == 1:
            from desk.app import COOKIE

            runtime.store.logout(client.cookies[COOKIE])
        if fault in {"cursor_cycle", "revoked"}:
            return httpx.Response(200, json={"data": [], "has_more": True, "last_id": "same"})
        page = result.json()
        field = "session_id" if fault == "wrong_session" else "subagent_id"
        page["data"][0][field] = "different"
        return httpx.Response(200, json=page)

    runtime.text_ai.transport = httpx.MockTransport(transport)
    result = send(client, "no-other-answer")
    assert provider.final not in result.text
    assert len(reads) <= (1 if fault == "revoked" else 3)
    assert len(provider.creations) == 1 and not provider.followups
    assert not provider.functions and not runtime.assistant.proposals()
