"""One execution policy for text and realtime voice.

The voice adapter still receives the next call from its provider. It does not
run the multi-step text loop. Both paths call execute_tool(), which validates
through the registry, applies the capability timeout, keeps one accepted
outcome per effect key, and writes one audit row.

A timeout does not retry the tool. The first stored outcome wins. A late
unapproved draft or review job is discarded, including when the worker
finishes after the caller has already been told the action timed out.
"""

import contextlib
from contextvars import ContextVar, copy_context
import hashlib
import json
import threading
from collections.abc import Callable
from typing import Any

from .store import DomainError, encode
from .tool_audit import channel_for


SENTENCES = {
    "cap": {
        "en": "The daily limit for hosted text calls has been reached. Nothing was changed.",
        "zh": "今天的托管文字调用已经到上限，没有做任何修改。",
    },
    "timeout": {
        "en": "This request reached its time limit. Nothing further was changed.",
        "zh": "这次请求达到了时间上限，没有继续修改。",
    },
    "refused": {
        "en": "That action is outside the tools this assistant can use. Nothing was changed.",
        "zh": "这个动作不在助理可用的工具里，没有做任何修改。",
    },
    "invalid": {
        "en": "I could not prepare that action. Nothing was saved.",
        "zh": "没能准备这个动作，没有保存任何内容。",
    },
    "steps": {
        "en": "Please identify the task you want to follow up.",
        "zh": "请明确要跟进哪件事。",
    },
    "unavailable": {
        "en": "The hosted model returned something I could not use. Nothing was changed.",
        "zh": "托管模型的回复无法使用，没有做任何修改。",
    },
    "tool_timeout": {
        "en": "That action took too long and was stopped. Nothing further was saved.",
        "zh": "这个动作超时并已停止，没有继续保存。",
    },
    "failed": {
        "en": "That action failed. Nothing was saved.",
        "zh": "这个动作失败了，没有保存任何内容。",
    },
    "cancelled": {
        "en": "That action was cancelled. Nothing was saved.",
        "zh": "这个动作已取消，没有保存任何内容。",
    },
    "limited": {
        "en": "Too many tool calls are in progress. Nothing was changed.",
        "zh": "工具调用太多，没有做任何修改。",
    },
    "prepared": {
        "en": "Prepared for review. Nothing was saved.",
        "zh": "已准备待审，没有保存。",
    },
}

CODE_KIND = {
    "TOOL_NOT_ALLOWED": "refused",
    "OWNER_SIGN_IN_REQUIRED": "refused",
    "TOOL_TIMEOUT": "tool_timeout",
    "TEXT_AI_UNAVAILABLE": "unavailable",
    "TOOL_ARGUMENTS_INVALID": "invalid",
    "PRESET_NOT_ALLOWED": "invalid",
    "TOOL_FAILED": "failed",
    "TOOL_CANCELLED": "cancelled",
    "TOOL_CALL_CONFLICT": "limited",
    "TOOL_LIMIT_REACHED": "limited",
    "TOOLS_BUSY": "limited",
}

_audit_off = threading.local()
_private_draft = ContextVar("desk_private_chat_draft", default=False)


def private_draft() -> bool:
    return _private_draft.get()


@contextlib.contextmanager
def private_draft_scope(enabled: bool):
    """Mark the provenance of new proposals, never confer approval authority."""
    token = _private_draft.set(enabled or private_draft())
    try:
        yield
    finally:
        _private_draft.reset(token)


def owner_message(kind: str, language: str = "en") -> str:
    row = SENTENCES.get(kind) or SENTENCES["invalid"]
    return row["zh" if language == "zh" else "en"]


def kind_for(code: str) -> str:
    return CODE_KIND.get(code, "invalid")


SCOPED_COMMERCE_TOOLS = frozenset({
    "merchant_search",
    "prepare_owner_plan",
    "plan_trip",
    "price_alert_status",
    "live_flight_search", "hotel_rate_search", "public_shop_search", "review_current_offer",
    "sandbox_flight_quote", "sandbox_shop_quote", "sandbox_shop_search", "sandbox_shop_revise", "booked_flight_calendar_draft", "revisit_flight_shortlist",
})
CLASSROOM_VOICE_QUOTES = frozenset({
    "merchant_search",
    "prepare_owner_plan",
    "plan_trip",
    "price_alert_status",
    "live_flight_search", "hotel_rate_search", "public_shop_search", "review_current_offer",
    "sandbox_shop_quote", "sandbox_shop_search", "sandbox_shop_revise",
})


OWNER_ONLY_TOOLS = frozenset(
    {
        "task_details",
        "task_query",
        "task_create_draft",
        "task_change_draft",
        "calendar_create_draft",
        "calendar_change_draft",
        "routine_skip_draft",
        "email_reply_draft",
        "mail_followup_draft",
        "mail_followup_status",
        "mail_followup_stop",
        "browser_research_draft",
        "browser_research_status",
        *SCOPED_COMMERCE_TOOLS,
        "flight_purchase_review",
        "email_status",
        "connected_app_query",
        "email_send_draft",
        "owner_search",
        "plate_summary",
        "owner_clock",
        "propose_plan",
        "application_sources",
        "application_source_read",
        "application_job_draft",
        "application_task_state",
        "application_artifact_read",
    }
)


def memory_blocked(name: object, allow_memory: bool) -> bool:
    """True when a paired session must not run this tool.

    Memory tools and the owner lookup tools stay on the owner session.
    Voice advertising uses the same check, so the model is not offered a tool
    the dispatcher would refuse.
    """
    if allow_memory or not isinstance(name, str):
        return False
    return name.startswith("memory_") or name in OWNER_ONLY_TOOLS


def voice_quote_allowed(name, offered):
    return name in CLASSROOM_VOICE_QUOTES and (offered is True or bool(offered and name in offered))


def tool_visible(name: str, allow_memory: bool, *, channel: str = "voice", classroom_quotes=False) -> bool:
    return not memory_blocked(name, allow_memory) and (name not in SCOPED_COMMERCE_TOOLS or channel == "text"
            or (channel == "voice" and voice_quote_allowed(name, classroom_quotes)))


def audit_suppressed() -> bool:
    return bool(getattr(_audit_off, "on", False))


@contextlib.contextmanager
def suppress_tool_audit():
    """Hide assistant.tool's own audit while execute_tool records the one row.

    Voice tests replace assistant.tool and only accept positional arguments, so
    the flag is thread-local instead of a new keyword on that call.
    """
    previous = audit_suppressed()
    _audit_off.on = True
    try:
        yield
    finally:
        _audit_off.on = previous


def effect_key(scope: str, name: str, arguments: dict) -> str:
    raw = encode({"scope": scope, "tool": name, "arguments": arguments})
    return "fx/" + hashlib.sha256(raw.encode()).hexdigest()


def discard_unapproved(runtime, result, prefix: str = "tool-discard") -> None:
    if not isinstance(result, dict):
        return
    proposal = result.get("proposal")
    if isinstance(proposal, dict) and isinstance(proposal.get("id"), str):
        with contextlib.suppress(DomainError):
            runtime.assistant.decide(proposal["id"], "cancel", prefix + "/" + proposal["id"])
    job = result.get("job")
    if isinstance(job, dict) and job.get("state") == "review" and isinstance(job.get("id"), str):
        with contextlib.suppress(DomainError):
            runtime.jobs.cancel(job["id"], prefix + "/" + job["id"], review_only=True)


def execute_tool(
    runtime,
    name: object,
    arguments: object,
    call_key: str,
    *,
    scope: str,
    allow_memory: bool = True,
    principal: dict | None = None,
    language: str = "en",
    channel: str | None = None,
    timeout: float | None = None,
    waiter: Callable[[threading.Event, float], bool] | None = None,
) -> dict:
    """Validate, run once, and return the tool result. Errors are dicts, not raises."""
    from .capabilities import CAPABILITIES, parse_call

    channel_name = channel or channel_for(call_key)
    raw = arguments if isinstance(arguments, dict) else {}
    try:
        capability, parsed = parse_call(name, arguments)
    except DomainError as error:
        result = {"error": error.code, "saved": False}
        _audit(
            runtime,
            name,
            raw,
            call_key,
            channel_name,
            error.code,
            result,
            language,
            CAPABILITIES,
        )
        return result
    from . import voice_commerce
    classroom_quotes = (channel_name == "voice" and capability.name in CLASSROOM_VOICE_QUOTES and
                        voice_commerce.quote_tools(runtime, principal))
    if not tool_visible(capability.name, allow_memory, channel=channel_name, classroom_quotes=classroom_quotes):
        result = {"error": "OWNER_SIGN_IN_REQUIRED", "saved": False}
        _audit(
            runtime,
            capability.name,
            parsed,
            call_key,
            channel_name,
            "OWNER_SIGN_IN_REQUIRED",
            result,
            language,
            CAPABILITIES,
        )
        return result
    key = effect_key(scope, capability.name, parsed)
    if capability.name == "routine_skip_draft":
        with runtime.store.connection() as conn:
            if runtime.store.settings(conn)["hide_private"]:
                return {"error": "PRIVATE_CONTEXT_HIDDEN", "saved": False}
    stored = _stored(runtime, key) if capability.risk != "read" else None
    if stored is not None:
        return stored
    seconds = capability.timeout if timeout is None else timeout
    return _run_bounded(
        runtime,
        capability.name,
        parsed,
        call_key,
        key,
        channel_name,
        language,
        seconds,
        waiter or _wait,
        CAPABILITIES,
        cache=capability.risk != "read",
        principal=principal,
        allow_memory=allow_memory,
    )


def _run_bounded(
    runtime,
    name: str,
    arguments: dict,
    call_key: str,
    key: str,
    channel_name: str,
    language: str,
    seconds: float,
    waiter: Callable[[threading.Event, float], bool],
    capabilities: dict,
    *,
    cache: bool,
    principal: dict | None,
    allow_memory: bool,
) -> dict:
    holder: dict[str, Any] = {}
    done = threading.Event()
    outcome_lock = threading.Lock()
    read_outcome = {}

    def claim(code, result):
        if cache:
            return _claim(runtime, key, code, result)
        # Read results are never persisted/replayed across revisions. Keep only
        # this call's timeout race outcome, without duplicating the draft policy.
        with outcome_lock:
            inserted = not read_outcome
            if inserted:
                read_outcome.update(code=code, result=result)
            return inserted, read_outcome["code"], read_outcome["result"]

    def work() -> None:
        produced: dict = {"error": "TOOL_FAILED", "saved": False}
        code = "TOOL_FAILED"
        try:
            try:
                with suppress_tool_audit(), private_draft_scope(allow_memory):
                    if name == "calendar_query" and not allow_memory:
                        value = runtime.assistant.tool(name, arguments, key, allow_memory=False)
                    elif name == "plate_summary" or (name == "connected_app_query" and arguments.get("view") == "last_refresh"):
                        value = runtime.assistant.tool(name, arguments, key, principal=principal)
                    else:
                        value = runtime.assistant.tool(name, arguments, key)
                produced = (
                    value if isinstance(value, dict) else {"error": "TOOL_FAILED", "saved": False}
                )
                code = "ok" if isinstance(value, dict) else "TOOL_FAILED"
            except DomainError as error:
                produced = tool_error(error)
                code = error.code
            except Exception:
                produced = {"error": "TOOL_FAILED", "saved": False}
                code = "TOOL_FAILED"
            holder["produced"] = produced
            inserted, outcome, stored = claim(code, produced)
            holder["stored"] = stored
            if outcome == "TOOL_TIMEOUT":
                discard_unapproved(runtime, produced)
            elif inserted:
                _audit(
                    runtime,
                    name,
                    arguments,
                    call_key,
                    channel_name,
                    outcome,
                    stored,
                    language,
                    capabilities,
                )
        finally:
            done.set()

    context = copy_context()
    threading.Thread(target=context.run, args=(work,), name="tool-policy", daemon=True).start()
    if waiter(done, seconds):
        return (
            holder.get("stored")
            or holder.get("produced")
            or {"error": "TOOL_FAILED", "saved": False}
        )
    timeout_result = {"error": "TOOL_TIMEOUT", "saved": False}
    inserted, outcome, stored = claim("TOOL_TIMEOUT", timeout_result)
    if inserted:
        _audit(
            runtime,
            name,
            arguments,
            call_key,
            channel_name,
            "TOOL_TIMEOUT",
            stored,
            language,
            capabilities,
        )
    if outcome == "TOOL_TIMEOUT":
        threading.Thread(
            target=lambda: _late(done, runtime, holder),
            name="tool-policy-late",
            daemon=True,
        ).start()
        return stored
    if not done.wait(max(seconds, 1)):
        return stored
    return holder.get("stored", stored)


def _late(done: threading.Event, runtime, holder: dict) -> None:
    done.wait()
    discard_unapproved(runtime, holder.get("produced"))


def _wait(done: threading.Event, seconds: float) -> bool:
    return done.wait(seconds)


def _stored(runtime, key: str):
    with runtime.store.connection() as conn:
        row = conn.execute("SELECT result FROM tool_effects WHERE call_key=?", (key,)).fetchone()
    if row is None:
        return None
    value = json.loads(row["result"])
    return value if isinstance(value, dict) else {"error": "TOOL_FAILED", "saved": False}


def _claim(runtime, key: str, outcome: str, result: dict):
    payload = encode(result)
    with runtime.store.connection(write=True) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO tool_effects(call_key, outcome, result) VALUES(?,?,?)",
            (key, outcome, payload),
        )
        inserted = conn.execute("SELECT changes()").fetchone()[0] == 1
        row = conn.execute(
            "SELECT outcome, result FROM tool_effects WHERE call_key=?", (key,)
        ).fetchone()
    return inserted, row["outcome"], json.loads(row["result"])


def outcome_message(outcome: str, result, language: str = "en") -> str:
    if outcome == "ok" and _pending_side_effect(result):
        return owner_message("prepared", language)
    if outcome == "ok" and isinstance(result, dict):
        if result.get("desk_vision") == "choose_source":
            from .tabletop.conversation import prompt
            return prompt(language)
        plan = result.get("plan")
        if (
            isinstance(plan, dict)
            and isinstance(plan.get("summary"), str)
            and plan["summary"].strip()
        ):
            return plan["summary"].strip()
    if outcome == "ok":
        return ""
    return owner_message(kind_for(outcome), language)


def ends_text_turn(name: str, result: dict) -> bool:
    from .capabilities import CAPABILITIES

    if name == "desk_vision_open" and result.get("desk_vision") == "choose_source":
        return True
    if name == "connected_app_query" and result.get("view") == "last_refresh":
        return True
    if name == "flight_purchase_review" and result.get("live_flight_review"):
        return True
    if name == "public_shop_search" and result.get("shopify_query"):
        return True
    if name == "merchant_search" and result.get("site_query"):
        return True
    if name == "price_alert_status" and result.get("watch_status_request") is True:
        return True
    if name == "plan_trip" and result.get("trip_request"):
        return True
    if name == "prepare_owner_plan" and result.get("personal_request"):
        return True
    if name == "review_current_offer" and result.get("offer_choice"):
        return True
    if name == "live_flight_search" and (result.get("market_flight_request") or result.get("error") == "FLIGHT_DIFFERENT_SEARCH_TERMS"):
        return True
    if name == "hotel_rate_search" and result.get("hotel_rate_query"):
        return True
    if name == "propose_plan" and result.get("error"):
        return True
    if result.get("error") == "TOOL_TIMEOUT":
        return True
    risk = CAPABILITIES[name].risk if name in CAPABILITIES else "refused"
    if risk != "read":
        return True
    return result.get("error") in {"OWNER_SIGN_IN_REQUIRED", "TOOL_NOT_ALLOWED"}


def text_effect_reply(message: str, result: dict, language: str):
    if result.get("view") == "last_refresh" and result.get("service") == "google_calendar":
        from .google_refresh_chat import reference

        return reference(result)
    error = result.get("error")
    if error:
        if error.startswith("SHOP_"):
            from .shop_checkout.conversation import failure
            return {"mode":"ai","kind":"clarify","message":failure(error,language),"saved":False,"error":error}
        if error.startswith("FLIGHT_"):
            from .flight_booking.conversation import failure
            return {"mode":"ai","kind":"clarify","message":failure(error,language),"saved":False,"error":error}
        return text_notice(language, kind_for(error), error)
    kind = "draft" if "proposal" in result else "job" if "job" in result else "reply"
    reply = {"mode": "ai", "kind": kind, "message": message, **result}
    reply.setdefault("saved", False)
    return reply


def text_notice(language: str, kind: str, error: str | None = None):
    reply = {
        "mode": "ai",
        "kind": "refused" if kind == "refused" else "clarify",
        "message": owner_message(kind, language),
        "saved": False,
    }
    if error:
        reply["error"] = error
    return reply


def _pending_side_effect(result: dict) -> bool:
    if not isinstance(result, dict) or result.get("error"):
        return False
    if isinstance(result.get("proposal"), dict):
        return True
    job = result.get("job")
    return isinstance(job, dict) and job.get("state") == "review"


def _audit(
    runtime, name, arguments, call_key, channel_name, outcome, result, language, capabilities
):
    message = outcome_message(outcome, result, language)
    risk = "refused"
    if isinstance(name, str) and name in capabilities:
        risk = capabilities[name].risk
    runtime.assistant.audit.record(
        name=name,
        arguments=arguments if isinstance(arguments, dict) else {},
        call_key=call_key,
        channel=channel_name,
        risk=risk,
        outcome=(result.get("status") or outcome)
        if name == "weather_query" and outcome == "ok" and isinstance(result, dict)
        else outcome,
        result=result,
        message=message,
    )


def tool_error(error: DomainError) -> dict:
    """Actionable validation guidance shared by text and realtime adapters."""
    result = {"error": error.code, "saved": False}
    if getattr(error, "tool_fields", None):
        result["fields"] = error.tool_fields
        result["hint"] = error.tool_hint
    elif error.code == "INVALID_OCCURRENCE":
        result["hint"] = (
            "For scope=occurrence copy occurrence_key from calendar_query. For the whole event use scope=series."
        )
    elif error.code in {"EVENT_NOT_FOUND", "VERSION_CONFLICT"}:
        result["hint"] = (
            "Query the current calendar/task/memory before retrying. A proposal id is not an event id; copy the current record id and version from the appropriate read tool."
        )
    return result
