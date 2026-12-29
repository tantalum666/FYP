"""Suggest repeated choices from approved, still-open plans. Never learn from merchant text."""

import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from ..calendar import iso
from .preferences import Preference, confirmed, product_category


def chosen(row):
    kind = row["kind"]
    spec = json.loads(row["brief"])
    if spec.get("skip_defaults") or spec.get("query", {}).get("skip_defaults"):
        return {}
    if kind == "trip":
        query = spec.get("query", {})
        return {
            "travel": {
                k: query[k]
                for k in (
                    "origin",
                    "nights",
                    "nonstop",
                    "checked_bag_kg",
                    "avoid_red_eye",
                    "refundable",
                    "hotel_brand",
                    "pace",
                )
                if query.get(k)
            }
        }
    if kind == "meal":
        task = json.loads(row["data"])
        if task.get("due_local"):
            return {
                "meal": {"meal_time": datetime.fromisoformat(task["due_local"]).strftime("%H:%M")}
            }
    if kind == "project":
        return {
            kind: {k: spec[k] for k in ("minutes", "period") if spec.get(k) and spec[k] != "any"}
        }
    if kind == "shopping":
        selected = {}
        for item in spec.get("items", ()):
            if item.get("skip_defaults"):
                continue
            area = product_category(item["query"])
            if area:
                # Two lines in a single list are not two independent decisions.
                selected[area] = (
                    {}
                    if area in selected
                    else {k: item[k] for k in ("color", "size") if item.get(k)}
                )
        return selected
    return {}


def suggestions(runtime, db, parent, facts):
    known = confirmed(facts)
    now = runtime.store.clock()
    since = iso(now - timedelta(days=90))
    # Don't reconstruct deleted preferences from older plans. Use only
    # choices made after the latest erasure, without retaining deleted text.
    removed = db.execute(
        "SELECT MAX(deleted_at) FROM owner_memories WHERE state='deleted'"
    ).fetchone()[0]
    counts = defaultdict(Counter)
    seen = set()
    for row in db.execute(
        """SELECT p.kind,p.brief,t.data FROM personal_arrangements p
            JOIN tasks t ON t.id=p.task_id WHERE p.parent IS ? AND p.created>?
            AND t.status IN ('todo','waiting','in_progress') AND t.paused=0
            AND json_extract(t.data,'$.visibility')='private' ORDER BY p.created DESC LIMIT 32""",
        (parent, max(since, removed or "")),
    ):
        for area, values in chosen(row).items():
            if area in known:
                continue
            for name, value in values.items():
                k = (area, name)
                counts[k][value] += 1
                seen.add(k)
    candidates = defaultdict(dict)
    for area, name in sorted(seen):
        frequency = counts[(area, name)]
        if len(frequency) == 1 and sum(frequency.values()) >= 2:
            candidates[area][name] = next(iter(frequency))
    result = []
    for category, values in candidates.items():
        try:
            result.append(Preference(category=category, **values))
        except ValueError:
            continue
    return result
