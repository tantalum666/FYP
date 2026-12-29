"""Short replies when there is no general conversation provider.

Only answer complete social phrases or explain unavailability. This layer
doesn't create drafts, connect an account, or execute a user's request.
"""

import re
import unicodedata


def answer(text, *, clarify=False):
    return {
        "mode": "local_rules", "kind": "clarify" if clarify else "reply",
        "saved": False, "message": text,
    }


def acknowledge(text, zh):
    words = unicodedata.normalize("NFKC", text).casefold().strip().rstrip(" ,。!?")
    if re.fullmatch(
        r"(?:(?:alice|爱丽丝|愛麗絲)[, ]*)?(?:你好|嗨|哈喽|早上好|晚上好|hello|hey|hi|good (?:morning|evening))"
        r"(?:[, ]*(?:alice|爱丽丝|愛麗絲))?|alice|爱丽丝|愛麗絲", words,
    ):
        return answer("我在。今天想先做点什么？" if zh else "Hi, I'm here. What would you like to do first?")
    if re.fullmatch(r"(?:谢谢|謝謝|多谢|多謝|辛苦了)(?:你|啦|了)?(?:[, ]*先这样)?|thanks|thank you", words):
        return answer("不客气。" if zh else "You're welcome.")
    if re.fullmatch(r"(?:你|alice )?(?:能|会|可以)(?:帮我)?做(?:些|点)?(?:什么|什麼|啥)|help|what can you do", words):
        return answer(
            "可以一起看日程、排待办，也可以为项目找准备时间。试试问我「今天先做什么？」"
            if zh else "I can help with your calendar, tasks and project preparation. Try “What should I do first today?”"
        )
    return None


def mail_guidance(runtime, text, zh):
    if not re.fullmatch(
        r"(?:(?:请|請|帮我|幫我|我想|查|查看|查询|看看|看|读|打开|一下|最近|今天|新|我的|发|写|一封)\s*){0,8}"
        r"(?:的)?(?:邮件|郵件|邮箱|收件箱)|(?:check|show|read|open|send|write) (?:my |an? )?(?:new )?(?:emails?|inbox|mail)",
        text.strip(" 。，,！!？?"), re.I,
    ):
        return None
    connected = any(a["connected"] for a in runtime.outbound_mail.snapshot()["accounts"])
    if not connected:
        return answer(
            "还没连接邮箱。请先在「连接」里登录邮箱。这次没有读取或发送邮件。"
            if zh else "Connect your email account in Connections first. I haven't read or sent any email.",
            clarify=True,
        )
    return answer(
        "邮箱已经连接，但当前只能使用本地功能。已关注的邮件可在对话中查看新回复。这次没有发送邮件。"
        if zh else "Your email is connected. In local mode you can see updates to followed threads in this conversation. Nothing was sent.",
        clarify=True,
    )


def unsupported(zh):
    return answer(
        "我还没听懂这件事。现在只能用本地功能，可以先说「今天先做什么」或「跟进：准备明天的材料」。"
        if zh else "I didn't catch that. In local mode, try “What should I do first today?” or “Track: prepare tomorrow’s materials”.",
        clarify=True,
    )
