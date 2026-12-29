"""One request's observable work. Never collect prompts, arguments or model reasoning."""

from contextlib import contextmanager
from contextvars import ContextVar
from time import monotonic

_active = ContextVar("desk_turn_activity", default=None)


class TurnActivity:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.started = clock()
        self.steps = []
        self.replayed = False

    def elapsed(self):
        return max(0, round((self.clock() - self.started) * 1000))

    def record(self, tool, outcome, saved=False, risk="read", *, source=None,
               model=None, duration_ms=None):
        if len(self.steps) < 32:
            step = {
                "tool": tool,
                "outcome": outcome,
                "saved": bool(saved),
                "at_ms": self.elapsed(),
                "risk": risk,
            }
            if source:
                step["source"] = source
            if model:
                step["model"] = model
            if duration_ms is not None:
                step["duration_ms"] = duration_ms
            self.steps.append(step)

    def snapshot(self):
        return {"elapsed_ms": self.elapsed(), "steps": list(self.steps)}


@contextmanager
def measure_turn():
    activity = TurnActivity()
    token = _active.set(activity)
    try:
        yield activity
    finally:
        _active.reset(token)


def note_tool(tool, outcome, saved=False, risk="read", *, source=None,
              model=None, duration_ms=None):
    activity = _active.get()
    if activity is not None:
        activity.record(tool, outcome, saved, risk, source=source, model=model, duration_ms=duration_ms)
