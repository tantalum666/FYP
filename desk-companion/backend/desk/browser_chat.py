"""Resolve an explicitly addressed public page in the ordinary composer.

Static reads use the existing credential-free public transport. Interactive work
belongs to the managed browser and its existing one-task consent and job receipt.
"""

import re
from urllib.parse import urlsplit

from .connectors.public_capture_transport import PublicCaptureClient
from .public_capture_policy import extract_static_text, validate_url
from .store import DomainError
from .tool_policy import execute_tool, text_effect_reply
from .turn_activity import note_tool

_URL = re.compile(r"https?://[^\s<>\u3000-\u303f\uff00-\uffef\u3400-\u9fff]+", re.I)
_OPEN = re.compile(
    r"^(?:(?:请|帮我|麻烦|替我)\s*)*(?:打开|访问|浏览|进入|去(?:一下)?|上网查看)"
    r"|^(?:please\s+)?(?:open|visit|browse|go to|navigate to)\b",
    re.I,
)
_READ = re.compile(
    r"(?:(?:请|帮我|麻烦)\s*)*(?:在本机|在本地|直接)?(?:读取|读一下|读一读|读)"
    r"(?:这(?:个|篇|一页)?|一下|公开|网页|页面|链接|网站|正文|的|\s)*"
    r"|(?:please\s+)?read\s+(?:(?:this|the|public|web|page|link|text|from|locally|on this desk)\s*)*",
    re.I,
)
_READ_END = re.compile(
    r"(?:的?(?:正文|开头|内容|前几行)|(?:and )?show (?:the |its )?(?:opening|first lines|text))?[。.!！?？\s]*",
    re.I,
)


def direct_request(runtime, payload, key, principal, *, on_event=None):
    if (
        not principal
        or principal.get("kind") != "owner"
        or not principal.get("session")
        or payload.attachment_ids
        or payload.voice_steer
        or payload.task_id
    ):
        return None
    text = payload.message.strip()
    matches = list(_URL.finditer(text))
    if len(matches) != 1:
        return None
    match = matches[0]
    prefix, suffix = text[: match.start()].strip(), text[match.end() :].strip()
    read = _READ.fullmatch(prefix + (" " if prefix.isascii() else "")) and _READ_END.fullmatch(
        suffix
    )
    if not read and not _OPEN.match(prefix):
        return None
    runtime.personal_context.require_visible(principal)
    address = match.group().rstrip(".,!?)")
    try:
        if not urlsplit(address).path:
            address += "/"
        target = validate_url(address)
    except (DomainError, ValueError):
        # Other URLs can require credentials, queries, or a wider task scope.
        # Leave those requests to the normal reviewed tool path.
        return None
    label = target.host
    zh = payload.language == "zh"
    if not read:
        result = execute_tool(
            runtime,
            "browser_research_draft",
            {
                "title": (f"浏览 {label}" if zh else f"Browse {label}"),
                "goal": text,
                "start_url": address,
                "engine": "managed",
            },
            key,
            scope=key,
            principal=principal,
            language=payload.language,
            channel="text",
        )
        return text_effect_reply(
            f"我可以在 {label} 上执行这项任务。" if zh else f"I can work on this at {label}.",
            result,
            payload.language,
        )
    # Public excerpts need no cloud session, screenshot, cookie, or saved-source grant.
    # Honour the operator's browser switch and recheck owner/session/privacy around network I/O.
    if not runtime.jobs.computer_use.enabled:
        return None

    def check():
        runtime.personal_context.require_visible(principal)

    name = "read_public_page"
    if on_event:
        on_event({"type": "tool", "phase": "started", "tool": name})
    outcome = "ok"
    try:
        response = PublicCaptureClient().fetch(address, checkpoint=check, allow_chunked=True)
        extracted = extract_static_text(response.raw, response.mime_type, checkpoint=check)
        check()
        excerpt = extracted.body.decode().strip()
        if not excerpt:
            raise DomainError("CAPTURE_EMPTY", 422)
        clipped = excerpt[:850] + ("…" if len(excerpt) > 850 else "")
        answer = (
            (f"{label} 的公开页面开头写道：" if zh else f"The public page at {label} starts with:")
            + "\n"
            + clipped
        )
    except DomainError as error:
        if error.code in {"PRIVATE_CONTEXT_HIDDEN", "OWNER_SIGN_IN_REQUIRED", "AUTH_REQUIRED"}:
            raise
        outcome = error.code
        answer = (
            f"未能读取 {label} 的公开正文。" if zh else f"I couldn’t read public text from {label}."
        )
    note_tool(name, outcome, source=address)
    if on_event:
        on_event(
            {"type": "tool", "phase": "finished", "tool": name, "outcome": outcome, "saved": False}
        )
    return {
        "kind": "public_page",
        "mode": "local_rules",
        "saved": False,
        "message": answer,
        "public_page": {"url": address, "read": outcome == "ok"},
    }
