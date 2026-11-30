"""Offer the local source picker. Neither entry can acquire an image."""

import re
import unicodedata

from ..weather_places import simplified

_CHINESE = re.compile(
    r"(?:请|麻烦|帮我|帮忙|替我)*"
    r"(?:"
    r"(?:打开|开始|启动|使用)(?:一下)?(?:本地)?桌面(?:视觉)?识别"
    r"|(?:看(?:一?看|一下)|识别|辨认|扫描)(?:一下)?(?:我的?)?(?:桌面上?|桌上|桌子上|台面上)"
    r"(?:都有|有|的)?(?:哪些|什么|这些)?(?:物品|东西|物件|定位牌)?"
    r"|(?:定位|找一?下)(?:桌面上?|桌上)?(?:的)?(?:4\s*号定位牌|(?:aruco\s*)?(?:id|标记)\s*4)"
    r")"
)
_ENGLISH = re.compile(
    r"(?:please )?(?:open (?:local )?desk vision|"
    r"what(?:['’]s| is| objects are| items are) on (?:my|the|this) (?:desk|table)|"
    r"(?:scan|inspect|look at) (?:my|the|this) (?:desk|table)|"
    r"where is (?:aruco )?(?:marker|id) 4 on (?:my|the|this) (?:desk|table))"
)


def picker():
    return {"desk_vision": "choose_source", "camera_started": False, "saved": False}


def prompt(language):
    return (
        "可以用摄像头或导入一张桌面图片。"
        if language == "zh"
        else "Choose your camera or import a picture of the desk."
    )


def direct_offer(payload):
    if payload.attachment_ids or payload.voice_steer:
        return None
    text = unicodedata.normalize("NFKC", payload.message).casefold().strip(" \t\n。.!?！？")
    if len(text) > 120:
        return None
    # A source preference is compatible with opening the picker. Leave all other
    # compound requests, discussions about photos, and historic results to the Session.
    text = simplified(text)
    text = re.sub(
        r"[,，]\s*(?:先)?(?:让我|我来|我想)(?:选|选择|导入)(?:一张)?(?:桌面)?(?:图片|照片)$",
        "",
        text,
    )
    if not (_CHINESE.fullmatch(text) or _ENGLISH.fullmatch(text)):
        return None
    return {"mode": "local_rules", "kind": "reply", "message": prompt(payload.language), **picker()}
