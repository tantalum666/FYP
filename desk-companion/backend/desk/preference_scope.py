"""A request can decline defaults. Neither a model nor this hint can grant a data read."""

import re
import unicodedata

from pydantic import Field

# Only the restriction survives into a plan. A recipient's name/relationship
# is not a merchant field or a new memory about the device owner.
_SKIP = re.compile(
    r"(?:不要|别|別|不用|不想|不按|不套|不使用|忽略|不沿用|不看|跳过|不考虑|不要按)"
    r"[^,。.!?]{0,11}(?:偏好|习惯|習慣|惯例|常用|平时|平時|默认|默認|喜好|老样子|我的尺码)"
    r"|(?:这次|这回|這次)(?:先)?不按(?:原来|以往|平常)"
    r"|\b(?:ignore|skip|disregard|without|don.t (?:use|apply)|do not (?:use|apply)) "
    r"(?:my |the )?(?:(?:saved|usual|normal) )?(?:defaults?|preference[s]?|habits?|size|usual)\b",
    re.I,
)
_OTHER = re.compile(
    r"(?:给|給|为|幫|帮|替|送|代)(?:我的?|一位|一个|个)?"
    r"(?:朋友|同事|同学|同學|家人|爸妈|爸爸|妈妈|姐姐|妹妹|哥哥|弟弟|孩子|他人|别人|別人|他|她|伴侣|客户|女友|男友)"
    r"|(?:送人|送礼|作[为為]礼物|不是(?:给|給)?我(?:自己)?(?:穿|用|买))"
    r"|\b(?:gift|present) for\b|\bfor (?:my |a |an )?(?:friend|sister|brother|parents?|partner|colleague|coworker|someone else|mom|mum|dad|child|her|him)\b",
    re.I,
)


def no_defaults(*, item=False):
    description = (
        "True when this item is a gift or for someone else, or the owner declines personal defaults. "
        "Never infer their size or color. Keep personal details out of product keywords."
        if item
        else "True for one-off requests where personal preferences must not be used or learned."
    )
    return Field(default=None, strict=True, description=description, exclude_if=lambda v: v is None)


def opted_out(words):
    return bool(_SKIP.search(unicodedata.normalize("NFKC", words)))


def another_buyer(words):
    return bool(_OTHER.search(unicodedata.normalize("NFKC", words)))
