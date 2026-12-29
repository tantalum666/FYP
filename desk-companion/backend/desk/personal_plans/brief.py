"""One read-only function shared by the normal text and Live conversations."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field, field_validator, model_validator

from ..schemas import StrictModel
from ..preference_scope import no_defaults
from ..shopify_catalog_provider import CatalogQuery
from .preferences import Preference

Id = Annotated[str, Field(pattern=r"^[a-f0-9]{32}$")]
Clock = Annotated[str, Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")]
Step = Annotated[str, Field(min_length=1, max_length=200)]
Kind = Literal[
    "meal",
    "project",
    "shopping",
    "trip",
    "preferences",
    "forget_preference",
    "list",
    "resume",
    "revise",
    "orders",
    "item",
    "return_to_list",
]


class Item(StrictModel):
    skip_defaults: bool | None = no_defaults(item=True)
    query: str = Field(
        min_length=1, max_length=85, description="Product keywords only, in English."
    )
    quantity: int = Field(default=1, strict=True, ge=1, le=25)
    color: str | None = Field(default=None, min_length=1, max_length=24)
    size: str | None = Field(default=None, min_length=1, max_length=24)

    @model_validator(mode="after")
    def product(self):
        CatalogQuery.model_validate(self.model_dump())
        return self


class Brief(StrictModel):
    kind: Kind
    skip_defaults: bool | None = no_defaults()
    title: str | None = Field(
        None, max_length=72, description="Concise user goal, no instructions."
    )
    venue: str | None = Field(
        None,
        min_length=1,
        max_length=90,
        description="Only a place or restaurant explicitly named by the owner. Never claim a reservation.",
    )
    day: date | None = Field(None, description="Meal date or deadline, in the owner's time zone.")
    earliest: date | None = Field(None, description="First permissible date.")
    at: Clock | None = Field(None, description="Meal start or deadline, HH:MM in local time.")
    period: Literal["morning", "afternoon", "evening", "any"] | None = None
    sessions: int | None = Field(
        None, strict=True, ge=1, le=8, description="Work blocks requested."
    )
    minutes: int | None = Field(None, strict=True, ge=15, le=240)
    weekdays: Literal["weekdays", "weekends", "any"] | None = None
    prep_minutes: int | None = Field(
        None,
        strict=True,
        ge=0,
        le=10080,
        description="Explicit lead time for the preparation reminder. 0 means no reminder.",
    )
    steps: list[Step] | None = Field(
        None,
        min_length=1,
        max_length=8,
        description="Useful individualized checklist. Actions for the owner, never completed claims.",
    )
    items: list[Item] | None = Field(
        None,
        min_length=1,
        max_length=4,
        description="Also allowed when a project or meal requires shopping. Only products the owner explicitly asks to price. No names, dates or addresses.",
    )
    budget_hkd: int | None = Field(
        None,
        strict=True,
        ge=1,
        le=10000000,
        description="Whole shopping list budget or combined trip price alert goal, HKD only.",
    )
    test_checkout: bool | None = Field(
        None, strict=True, description="Shopping rehearsal only. Do not offer live payment."
    )
    preference: Preference | None = None
    number: int | None = Field(
        None,
        strict=True,
        ge=1,
        le=20,
        description="Displayed position in the current list, not an ID.",
    )
    watch: bool | None = Field(
        None, strict=True, description="Offer change notifications on the approved trip."
    )
    alternatives: bool | None = Field(
        None,
        strict=True,
        description="For resume only. Show alternatives to the saved trip, never substitute.",
    )
    calendar: bool | None = Field(
        None, strict=True, description="Include time on the private desk calendar."
    )

    @field_validator("title")
    @classmethod
    def clean(cls, value):
        return (" ".join(value.split()) or None) if value else None

    @model_validator(mode="after")
    def relevant(self):
        if self.preference and self.kind not in {"preferences", "forget_preference"}:
            raise ValueError("Manage preferences separately.")
        if self.items and self.kind not in {"shopping", "revise", "meal", "project"}:
            raise ValueError("Items require a shopping plan.")
        if self.kind == "forget_preference" and not self.preference:
            raise ValueError("Choose a category to forget.")
        if (
            not self.items
            and self.kind not in {"revise", "trip", "shopping"}
            and self.budget_hkd is not None
        ):
            raise ValueError("An itemized price is required for a budget.")
        return self


class Control(StrictModel):
    id: Id
    action: Literal[
        "trip",
        "preferences",
        "refresh",
        "resume",
        "item",
        "list",
        "orders",
        "reschedule",
        "habit",
        "adjust",
        "alternatives",
    ]
    number: int | None = Field(None, strict=True, ge=1, le=10)


class Decision(StrictModel):
    task_id: Id | None = None
    conversation_id: str | None = Field(None, max_length=128)
    action: Literal["save", "stop", "undo", "check", "renew", "complete", "step"]
    version: int | None = Field(None, strict=True, ge=1)
    step: int | None = Field(None, strict=True, ge=1, le=20)
    done: bool | None = Field(None, strict=True)
    calendar: bool | None = Field(None, strict=True)
    reminders: bool | None = Field(None, strict=True)
    watch: bool | None = Field(None, strict=True)
    across_logins: bool = Field(False, strict=True)

    @model_validator(mode="after")
    def standing_only_for_explicit_watch(self):
        if self.across_logins and not (self.action == "save" and self.watch):
            raise ValueError("An extended check needs its own explicit approval.")
        return self


TOOL = {
    "name": "prepare_owner_plan",
    "description": (
        "Use first to PREVIEW a concrete plan for a project/deadline (project), group meal/gathering (meal), "
        "or shopping list (shopping, 1-4 named products, HKD only). It checks calendars and/or actual Shopify "
        "products. For a project or meal plus a shopping request use ONE project or meal call with items. "
        "Translate product labels to English. Create a short practical checklist for this specific goal. "
        "Use item with number to recheck one line of the immediately preceding shopping list. "
        "Use return_to_list to go back from that seller to the list. "
        "Use trip only to keep, watch or prepare for a travel option already shown. Use list for saved plans, "
        "resume to revisit one, orders to verify an original order, revise to change only stated fields of a draft. "
        "Use preferences with a typed category to remember regular travel, clothes, product, study or meal habits. "
        "Use English color, brand and size labels. Set only stated preferences. Omit preference to review them. "
        "forget_preference previews removal of ONE group. Dates use the owner's local clock. Omit unknowns. "
        "No booking, purchase, external contact, calendar or memory write occurs. A tap on the specific review is required."
    ),
    "parameters": Brief.model_json_schema(),
}
