"""Typed defaults backed by ordinary editable owner memories. No order or payment fields."""

import re
from typing import Literal

from pydantic import Field, field_validator, model_validator

from ..schemas import StrictModel
from ..preference_scope import another_buyer, opted_out
from ..shopify_catalog_provider import CatalogQuery

Area = Literal[
    "travel", "tshirt", "shoes", "trousers", "headphones", "backpack", "usb", "project", "meal"
]
LABELS = {
    "travel": ("出行", "Travel"),
    "tshirt": ("T 恤", "T-shirts"),
    "shoes": ("鞋子", "Shoes"),
    "trousers": ("裤子", "Trousers"),
    "headphones": ("耳机", "Headphones"),
    "backpack": ("背包", "Backpacks"),
    "usb": ("U 盘", "USB drives"),
    "project": ("项目准备", "Project work"),
    "meal": ("聚餐", "Meals"),
}
CATEGORIES = {
    "tshirt": r"t\s*[- ]?\s*(?:shirts?\b|恤)|短袖上衣",
    "shoes": r"\b(?:shoes|sneakers|trainers)\b|运动鞋|跑鞋|球鞋|鞋子",
    "trousers": r"\b(?:trousers|jeans|pants)\b|牛仔裤|长裤|裤子",
    "headphones": r"\b(?:headphones|earbuds|earphones)\b|耳机",
    "backpack": r"\b(?:backpacks?|rucksacks?)\b|背包|双肩包",
    "usb": r"\b(?:usb(?:[- ]?[ac])?\s*(?:flash |thumb )?(?:drives?|sticks?)|flash drives?)\b|u\s*盘",
}
FIELDS = {
    "origin": "出发机场",
    "nights": "晚数",
    "nonstop": "只坐直飞",
    "avoid_red_eye": "避开红眼航班",
    "checked_bag_kg": "托运公斤",
    "preference": "排序",
    "hotel_brand": "常住品牌",
    "refundable": "只看可退款房型",
    "pace": "旅行节奏",
    "size": "尺码",
    "color": "颜色",
    "brand": "常用品牌",
    "period": "时段",
    "minutes": "每次分钟",
    "meal_time": "用餐时间",
}
VALUES = {
    "price": "价格",
    "time": "时间",
    "comfort": "酒店",
    "balanced": "综合",
    "relaxed": "宽松",
    "full": "充实",
    "morning": "上午",
    "afternoon": "下午",
    "evening": "晚上",
    True: "是",
    False: "否",
}
SHOP_FIELDS = {"brand", "color", "size"}
ALLOWED = {
    "travel": {
        "origin",
        "nights",
        "nonstop",
        "avoid_red_eye",
        "checked_bag_kg",
        "preference",
        "hotel_brand",
        "refundable",
        "pace",
    },
    "project": {"period", "minutes"},
    "meal": {"meal_time", "minutes"},
}


class Preference(StrictModel):
    category: Area
    origin: str | None = Field(None, pattern="^[A-Z]{3}$")
    nights: int | None = Field(None, ge=1, le=21, strict=True)
    nonstop: bool | None = Field(None, strict=True)
    avoid_red_eye: bool | None = Field(None, strict=True)
    checked_bag_kg: int | None = Field(None, ge=0, le=60, strict=True)
    preference: Literal["price", "time", "comfort", "balanced"] | None = None
    hotel_brand: str | None = None
    refundable: bool | None = Field(None, strict=True)
    pace: Literal["relaxed", "full"] | None = None
    size: str | None = None
    color: str | None = None
    brand: str | None = None
    period: Literal["morning", "afternoon", "evening"] | None = None
    minutes: int | None = Field(None, ge=15, le=240, strict=True)
    meal_time: str | None = Field(None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")

    @field_validator("size", "color", "brand", "hotel_brand")
    @classmethod
    def short_label(cls, value):
        if value is None:
            return value
        value = " ".join(value.split())
        if not re.fullmatch(r"[\w&.'+\- ]{1,32}", value) or re.search(
            r"\d{6}|(?:\d[ .-]*){8}|https?|ignore|instruction|password|地址|电话|手机|忽略|指令|支付|付款|邮箱",
            value,
            re.I,
        ):
            raise ValueError("Use a short option or brand name.")
        return value

    @model_validator(mode="after")
    def typed(self):
        if not self.defaults().keys() <= ALLOWED.get(self.category, SHOP_FIELDS):
            raise ValueError("This field belongs to a different category.")
        if self.origin:
            from ..trip_planning.places import locate

            if self.origin not in locate(self.origin)[1]:
                raise ValueError("Unknown airport.")
        return self

    def defaults(self):
        return self.model_dump(exclude_none=True, exclude={"category"})

    def body(self):
        parts = [LABELS[self.category][0] + "偏好"]
        for field, value in self.defaults().items():
            display = (
                VALUES.get(value, value)
                if field
                in {"nonstop", "avoid_red_eye", "refundable", "preference", "pace", "period"}
                else value
            )
            parts.append(FIELDS[field] + " " + str(display))
        return " · ".join(parts)


def parse(body):
    """Reject ambiguous edits, extra instructions or duplicate fields instead of guessing."""
    title, *pairs = body.split(" · ")
    category = next((k for k, (cn, _) in LABELS.items() if title == cn + "偏好"), None)
    if not category or not pairs:
        return None
    keys = {cn: k for k, cn in FIELDS.items()}
    names = {cn: v for v, cn in VALUES.items()}
    values = {}
    try:
        for part in pairs:
            key, value = part.split(" ", 1)
            field = keys[key]
            if field in values:
                return None
            if field in {"minutes", "checked_bag_kg", "nights"}:
                value = int(value)
            elif field in {
                "nonstop",
                "avoid_red_eye",
                "refundable",
                "preference",
                "pace",
                "period",
            }:
                value = names[value]
            values[field] = value
        return Preference(category=category, **values)
    except (KeyError, ValueError, TypeError):
        return None


def confirmed(facts):
    groups = {}
    for fact in facts:
        if fact.get("source") not in {"owner", "assistant_confirmed"}:
            continue
        if pref := parse(fact["body"]):
            groups.setdefault(pref.category, []).append((fact, pref))
    return groups


def defaults(facts, area):
    rows = confirmed(facts).get(area, [])
    return rows[0][1].defaults() if len(rows) == 1 else {}


def product_category(keywords):
    hits = [k for k, pattern in CATEGORIES.items() if re.search(pattern, keywords, re.I)]
    return hits[0] if len(hits) == 1 else None


def shopping_defaults(facts, query, words=""):
    """Explicit variants override a saved option. Brand affects ordering only, never the API query."""
    skip = query.skip_defaults or opted_out(words) or another_buyer(words)
    query = query.model_copy(update={"skip_defaults": None})
    category = product_category(query.query)
    if skip or not category:
        return query, {}
    values = defaults(facts, category)
    if not values:
        return query, {}
    text = query.query + " " + words
    tags = {
        "size": r"(?<![a-z0-9'’])(?:[2-5]?x*[sml]|medium|large|small|size|any size|\d+(?:GB|TB))(?![a-z0-9'’])|码|尺寸|容量",
        "color": r"\b(?:red|white|black|blue|green|grey|gray|pink|purple|yellow|brown|any colou?r)\b|颜色|顏色|[白黑红蓝绿灰黄粉橙紫棕褐]色?",
        "brand": r"不限品牌|不要.{0,8}牌|品牌不限|别的牌子|其他品牌|any brand|brand doesn't matter",
    }
    applied = {
        k: v
        for k, v in values.items()
        if not getattr(query, k, None) and not re.search(tags[k], text, re.I)
    }
    options = {k: v for k, v in applied.items() if k != "brand"}
    return CatalogQuery.model_validate({**query.model_dump(), **options}), applied


def matches_brand(offer, brand):
    return bool(
        brand
        and any(
            re.search(
                r"(?<![a-z0-9])" + re.escape(brand.casefold()) + r"(?![a-z0-9])",
                (offer.get(k) or "").casefold(),
            )
            for k in ("title", "seller")
        )
    )
