"""Li Wenhua's personally calibrated neck-tilt and head-down baseline."""

from dataclasses import dataclass
from math import atan2, degrees

from .posture import Observation

ANGLE_OFFSET_DEGREES = 11.0
NOSE_OFFSET = 0.08
EAR_DROP = 0.14
ALERT_MS = 3000
MAX_GAP_MS = 2000


@dataclass(frozen=True)
class Geometry:
    view: str
    angle: float
    nose_ratio: float
    ear_ratio: float


def geometry(frame: Observation) -> Geometry | None:
    if frame.person_count != 1 or frame.brightness < 30:
        return None
    points = frame.landmarks

    def visible(name):
        p = points.get(name)
        return (
            p is not None
            and min(p.visibility, p.presence) >= 0.65
            and 0.025 <= p.x <= 0.975
            and 0.025 <= p.y <= 0.975
        )

    if not visible("nose"):
        return None
    sides = [s for s in ("left", "right") if visible(s + "_ear") and visible(s + "_shoulder")]
    if not sides:
        return None
    nose = points["nose"]
    shoulders = [points[s + "_shoulder"] for s in sides]
    ears = [points[s + "_ear"] for s in sides]
    count = len(sides)
    shoulder_x = sum(p.x for p in shoulders) / count
    shoulder_y = sum(p.y for p in shoulders) / count
    ear_x = sum(p.x for p in ears) / count
    ear_y = sum(p.y for p in ears) / count
    width = (
        abs(shoulders[0].x - shoulders[1].x) if count == 2 else 2 * abs(shoulder_x - nose.x)
    ) * frame.frame_width
    if width < 20:
        return None
    dx = abs(ear_x - shoulder_x) * frame.frame_width
    dy = abs(ear_y - shoulder_y) * frame.frame_height
    if dy < 1e-5:
        return None
    return Geometry(
        "both" if count == 2 else sides[0],
        degrees(atan2(dx, dy)),
        (nose.y - shoulder_y) * frame.frame_height / width,
        dy / width,
    )


@dataclass(frozen=True)
class Reading:
    state: str
    measurement: Geometry | None = None
    cues: tuple[str, ...] = ()
    elapsed_ms: int = 0


class PostureMonitor:
    def __init__(self):
        self.source = None
        self.reference: Geometry | None = None
        self.last_ms: int | None = None
        self.started_ms: int | None = None

    def break_continuity(self):
        self.started_ms = None

    def read(self, frame: Observation, *, calibrate: bool = False) -> Reading:
        source = (frame.camera_id, frame.frame_width, frame.frame_height)
        if self.source != source:
            self.source, self.reference = source, None
            self.last_ms = self.started_ms = None
        now = frame.captured_ms
        if self.last_ms is not None:
            if now <= self.last_ms:
                self.started_ms = None
                return Reading("unknown")
            if now - self.last_ms > MAX_GAP_MS:
                self.started_ms = None
        self.last_ms = now
        live = geometry(frame)
        if live is None:
            self.started_ms = None
            return Reading("unknown")
        if calibrate:
            self.reference = live
            self.started_ms = None
            return Reading("calibrated", live)
        base = self.reference
        if base is None or base.view != live.view:
            self.started_ms = None
            return Reading("needs_reference", live)
        cues = []
        if live.angle > base.angle + ANGLE_OFFSET_DEGREES:
            cues.append("neck tilt")
        if live.nose_ratio > base.nose_ratio + NOSE_OFFSET or live.ear_ratio < base.ear_ratio * (
            1 - EAR_DROP
        ):
            cues.append("head down")
        if not cues:
            self.started_ms = None
            return Reading("within_reference", live)
        if self.started_ms is None:
            self.started_ms = now
        elapsed = now - self.started_ms
        return Reading("alert" if elapsed >= ALERT_MS else "checking", live, tuple(cues), elapsed)
