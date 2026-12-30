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
_PUBLIC_ITEM = re.compile(
    r"https://(?:item\.taobao\.com|detail\.tmall\.com)/item\.htm\?id=[1-9][0-9]{4,19}"
)
_MERCHANT = re.compile(
    r"[买買購购]|[订訂](?:一?[间間个個])?|酒店|民宿|房型|房[价價]|商品|款式|库存|[价價]格|多少[钱錢]|"
    r"\b(?:buy|shop|purchase|product|stock|price|hotel|book|reservation|room|checkout)\b", re.I
)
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
    commercial = bool(matches and _MERCHANT.search(_URL.sub("",text)))
    zh = payload.language == "zh"
    if commercial and len(matches)!=1:
        return {"kind":"clarify","mode":"local","saved":False,"message":
                "请一次发一个公开的商品或酒店链接。" if zh else "Send one public product or hotel link at a time."}
    if len(matches) != 1:
        return None
    match = matches[0]
    prefix, suffix = text[: match.start()].strip(), text[match.end() :].strip()
    read = _READ.fullmatch(prefix + (" " if prefix.isascii() else "")) and _READ_END.fullmatch(
        suffix
    )
    if not read and not commercial and not _OPEN.match(prefix):
        return None
    runtime.personal_context.require_visible(principal)
    address = match.group().rstrip(".,!?)")
    try:
        if not urlsplit(address).path:
            address += "/"
        # A numeric public product identifier can be the whole identity of
        # the item. Only recognise these exact seller links for a new scoped
        # browser proposal. Static captures and arbitrary queries stay closed.
        item_link = commercial and not read and _PUBLIC_ITEM.fullmatch(address)
        target = validate_url(address.partition("?")[0] if item_link else address)
    except (DomainError, ValueError):
        if commercial:
            return {"kind":"clarify","mode":"local","saved":False,"message":
                "请发不含登录、跟踪或付款参数的公开 HTTPS 页面。我没有访问这个链接。" if zh else
                "Send a public HTTPS page without login, tracking or checkout parameters. I haven't opened this link."}
        # Other URLs can require credentials, queries, or a wider task scope.
        # Leave those requests to the normal reviewed tool path.
        return None
    label = target.host
    if not read:
        if commercial:
            from .merchant_sites.request import test_mode
            from .shopify_catalog_provider import DENIED
            if (DENIED.search(prefix+" "+suffix) or test_mode(text)
                    or re.search(r"(?:^|/)(?:account|checkout|pay|payment|orders?|cart|login|sign-in|logout)(?:/|$)",target.path,re.I)):
                return {"kind":"clarify","mode":"local","saved":False,"message":
                    "请只提供公开商品页或酒店介绍页和查价条件。不会在真实网站测试付款。" if zh else
                    "Use a public product or property page and search criteria only. No test payments on live sites."}
        goal = text
        if commercial:
            # The owner sees the exact public origin and original conditions before
            # sharing anything. This proposal never carries an order or payment tool.
            terms = (prefix+" "+suffix).strip()[:900]
            goal = (("只查公开价格、库存、费用和条款。不登录、不填表、不添加购物车、不预订、不付款。"
                     "若页面被拦截或没有匹配结果，请明确说明。用户查价条件为 " if zh else
                     "Check public prices, availability, fees and terms only. No sign-in, forms, cart, "
                     "booking or payment. Report any block or missing result. Requested criteria are ") + terms)
        result = execute_tool(
            runtime,
            "browser_research_draft",
            {
                "title": (f"浏览 {label}" if zh else f"Browse {label}"),
                "goal": goal,
                "start_url": address,
                "engine": "managed",
            },
            key,
            scope=key,
            principal=principal,
            language=payload.language,
            channel="text",
        )
        if commercial:
            return text_effect_reply(
                f"可以在 {label} 核对公开信息。确认浏览范围后再查，不会提交订单。" if zh else
                f"Review the lookup on {label} before I browse. I won't place an order.",
                result, payload.language,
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
