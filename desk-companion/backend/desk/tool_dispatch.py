"""Bounded per-session tool dispatch without blocking realtime receive loops.

Cancelling an asyncio.to_thread waiter does not stop the underlying thread. Each
invocation therefore retains a thread-safe cancellation flag and discards any late
unapproved proposal in the thread itself, including after the socket has closed.
"""

import asyncio
import hashlib
import json
import threading
from dataclasses import dataclass, field

from .store import DomainError, encode
from .tool_policy import discard_unapproved, execute_tool, kind_for, owner_message, voice_quote_allowed


@dataclass
class Invocation:
    event: dict
    signature: str
    grant: object = None
    cancelled: threading.Event = field(default_factory=threading.Event)
    lock: threading.RLock = field(default_factory=threading.RLock)
    result: dict | None = None
    task: asyncio.Task | None = None
    delivered: bool = False


class ToolDispatcher:
    def __init__(self, runtime, session_id, *, allow_memory=True, language="en", principal=None, task_id=None, classroom_quotes=False):
        self.runtime, self.session_id = runtime, session_id
        self.allow_memory = allow_memory
        self.principal, self.task_id = principal, task_id
        self.classroom_quotes = classroom_quotes
        self.language = "zh" if language == "zh" else "en"
        self.calls: dict[str, Invocation] = {}
        self.results = asyncio.Queue(maxsize=64)
        self.slots = asyncio.Semaphore(2)
        self.closed = False
        self.generation = 0
        self.review_only = False

    def _enqueue(self, event, result):
        try:
            self.results.put_nowait((event, result))
        except asyncio.QueueFull:
            raise DomainError("TOOL_LIMIT_REACHED", 429) from None

    def _audit_reject(self, event, code):
        call_id = event.get("id")
        if isinstance(call_id, str) and 1 <= len(call_id) <= 150:
            call_key = "voice/" + hashlib.sha256((self.session_id + call_id).encode()).hexdigest()
        else:
            call_key = "voice/rejected"
        arguments = event.get("arguments")
        name = event.get("name")
        from .capabilities import CAPABILITIES

        risk = CAPABILITIES[name].risk if isinstance(name, str) and name in CAPABILITIES else "refused"
        self.runtime.assistant.audit.record(
            name=name,
            arguments=arguments if isinstance(arguments, dict) else {},
            call_key=call_key,
            channel="voice",
            risk=risk,
            outcome=code,
            result={"error": code, "saved": False},
            message=owner_message(kind_for(code), self.language),
        )

    def submit(self, event, *, refusal=None):
        if self.closed:
            return
        # A queued result must keep its interruption fence even if its completed
        # invocation is later recycled. This also covers rejected requests.
        event = {**event, "_dispatch_generation": self.generation}
        call_id = event.get("id")
        if not isinstance(call_id, str) or not 1 <= len(call_id) <= 150:
            self._audit_reject(event, "TOOL_ARGUMENTS_INVALID")
            raise DomainError("TOOL_ARGUMENTS_INVALID", 422)
        arguments = event.get("arguments", {})
        try:
            arguments = json.loads(arguments) if isinstance(arguments, str) else arguments
            if not isinstance(arguments, dict) or len(encode(arguments)) > 20000:
                raise ValueError()
        except (TypeError, ValueError):
            self._audit_reject(event, "TOOL_ARGUMENTS_INVALID")
            self._enqueue(event, {"error": "TOOL_ARGUMENTS_INVALID", "saved": False})
            return
        event = {**event, "arguments": arguments}
        signature = encode({"name": event.get("name"), "arguments": arguments})
        old = self.calls.get(call_id)
        if old:
            if old.signature != signature:
                self._audit_reject(event, "TOOL_CALL_CONFLICT")
                self._enqueue(event, {"error": "TOOL_CALL_CONFLICT", "saved": False})
            elif old.result is not None and old.delivered:
                old.delivered = False
                self._enqueue(event, old.result)
            return  # An in-flight duplicate shares the original response.
        if len(self.calls) >= 32:
            # Retain ordinary calls so interruption can still cancel their
            # drafts. One extra slot is reserved for safety stop, and only a
            # completed stop may be evicted to admit a later stop.
            completed_stop = next(
                (
                    key
                    for key, call in self.calls.items()
                    if call.event["name"] == "stop_physical_outputs"
                    and call.result is not None
                    and call.task is not None
                    and call.task.done()
                    and call.delivered
                ),
                None,
            )
            if event["name"] != "stop_physical_outputs":
                self._audit_reject(event, "TOOL_LIMIT_REACHED")
                self._enqueue(event, {"error": "TOOL_LIMIT_REACHED", "saved": False})
                return
            if completed_stop is not None:
                del self.calls[completed_stop]
            elif len(self.calls) >= 33:
                self._audit_reject(event, "TOOLS_BUSY")
                self._enqueue(event, {"error": "TOOLS_BUSY", "saved": False})
                return
        pending_limit = 9 if event["name"] == "stop_physical_outputs" else 8
        if sum(call.result is None for call in self.calls.values()) >= pending_limit:
            self._audit_reject(event, "TOOLS_BUSY")
            self._enqueue(event, {"error": "TOOLS_BUSY", "saved": False})
            return
        grant = (self.runtime.permissions.capture(self.principal, self.task_id)
                 if self.principal and not self.review_only else None)
        call = Invocation(event, signature, grant=grant)
        self.calls[call_id] = call
        if self.review_only and event.get("name") in ("mail_followup_stop", "computer_job_cancel"):
            # These tools would modify running work without creating a draft.
            # Emergency stop for physical outputs remains available.
            refusal = {"error": "TOOL_NOT_ALLOWED", "saved": False,
                       "message": "Use the on-screen control to stop this task."}
        if refusal is not None:
            self._audit_reject(event, refusal["error"])
            call.result = refusal
            self._enqueue(event, refusal)
            return
        call.task = asyncio.create_task(self._run(call))

    def _discard(self, result):
        discard_unapproved(self.runtime, result, "voice-discard")

    @staticmethod
    def _cancelled_result(result=None):
        if result and result.get("authorization", {}).get("mode") in {"full", "proactive"} and (result.get("saved") or result.get("queued")):
            # Interruption cannot erase an already committed effect or its receipt.
            return {**result, "error": "TOOL_CANCELLED", "interrupted": True}
        return {"error": "TOOL_CANCELLED", "saved": False}

    def _invoke(self, call):
        if call.cancelled.is_set():
            result = {"error": "TOOL_CANCELLED", "saved": False}
            self._audit_reject(call.event, "TOOL_CANCELLED")
        else:
            call_key = "voice/" + hashlib.sha256(
                (self.session_id + call.event["id"]).encode()
            ).hexdigest()
            needs_identity = call.event["name"] in {"plate_summary", "connected_app_query"} or (
                voice_quote_allowed(call.event["name"], self.classroom_quotes)
            )
            result = execute_tool(
                self.runtime,
                call.event["name"],
                call.event["arguments"],
                call_key,
                scope=self.session_id + "\n" + call.event["id"],
                allow_memory=self.allow_memory,
                principal=self.principal if needs_identity else None,
                language=self.language,
                channel="voice",
            )
        with call.lock:
            from .capabilities import CAPABILITIES
            capability = CAPABILITIES.get(call.event["name"])
            if (not self.review_only and not call.cancelled.is_set() and call.grant is not None
                    and capability and capability.risk == "draft"):
                result = self.runtime.permissions.apply_reply(
                    result, call.grant, language=self.language, cancelled=call.cancelled.is_set,
                )
            if call.cancelled.is_set():
                self._discard(result)
                result = self._cancelled_result(result)
            call.result = result
        return result

    async def _run(self, call):
        # A hardware stop must not wait behind normal queries or draft preparation.
        if call.event["name"] == "stop_physical_outputs":
            result = await asyncio.to_thread(self._invoke, call)
        else:
            async with self.slots:
                result = await asyncio.to_thread(self._invoke, call)
        if not self.closed:
            await self.results.put((call.event, result))

    def _cancel(self, ids=None, pending_only=False):
        for call_id, call in list(self.calls.items()):
            if (ids is not None and call_id not in ids) or (pending_only and call.delivered):
                continue
            with call.lock:
                call.cancelled.set()
                self._discard(call.result)
                if call.result is not None:
                    call.result = self._cancelled_result(call.result)

    async def cancel(self, ids=None):
        if ids is None:
            self.generation += 1
        # Fence delivery immediately on the event-loop thread, before waiting
        # for any database cleanup or occupied worker thread.
        for call_id, call in self.calls.items():
            if ids is None or call_id in ids:
                call.cancelled.set()
        await asyncio.to_thread(self._cancel, ids)

    def current_result(self, event, result):
        if event.get("_dispatch_generation", self.generation) != self.generation:
            return self._cancelled_result(result)
        call = self.calls.get(event["id"])
        if call and call.cancelled.is_set() and result.get("error") != "TOOL_CALL_CONFLICT":
            return self._cancelled_result(result)
        return result

    def delivered(self, call_id, result):
        call = self.calls.get(call_id)
        # Rejected duplicate arguments share an ID, not the original response.
        # Only delivery of this invocation's own result releases disconnect
        # cleanup. A rejection must leave the pending producer cancellable.
        if call is not None and result is call.result:
            call.delivered = True

    def stop_accepting(self, *, cancel_delivered=False):
        self.closed = True
        for call in self.calls.values():
            if cancel_delivered or not call.delivered:
                call.cancelled.set()

    async def close(self):
        self.stop_accepting()
        await asyncio.to_thread(self._cancel, None, True)
        tasks = [call.task for call in self.calls.values() if call.task]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
