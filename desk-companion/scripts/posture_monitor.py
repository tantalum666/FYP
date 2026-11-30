"""Run Li Wenhua's PostureMonitor-K locally. C calibrates the next frame and Q quits."""

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from desk.agents.camera import observation  # noqa: E402
from desk.posture import Observation  # noqa: E402
from desk.posture_monitor import PostureMonitor  # noqa: E402

CONNECTIONS = (
    (11, 12),
    (11, 13),
    (13, 15),
    (12, 14),
    (14, 16),
    (11, 23),
    (12, 24),
    (23, 24),
    (0, 1),
    (1, 2),
    (2, 3),
    (0, 4),
    (4, 5),
    (5, 6),
    (7, 8),
)


def paint(cv2, frame, people, reading):
    height, width = frame.shape[:2]
    if len(people) == 1:
        points = {
            i: (int(p.x * width), int(p.y * height))
            for i, p in enumerate(people[0])
            if min(p.visibility, p.presence) >= 0.65 and 0 <= p.x < 1 and 0 <= p.y < 1
        }
        for a, b in CONNECTIONS:
            if a in points and b in points:
                cv2.line(frame, points[a], points[b], (0, 255, 255), 2)
        for pt in points.values():
            cv2.circle(frame, pt, 4, (0, 255, 0), -1)
    label = {
        "unknown": "Cannot assess",
        "needs_reference": "Press C to calibrate this view",
        "calibrated": "Reference saved",
        "within_reference": "Within reference",
    }.get(reading.state)
    if label is None:
        label = f"{reading.state.upper()} · {' + '.join(reading.cues)} ({reading.elapsed_ms / 1000:.1f}s)"
    cv2.rectangle(frame, (5, 5), (min(width - 1, 590), 76), (27, 26, 24), -1)
    cv2.putText(
        frame,
        label.replace("·", "-"),
        (14, 32),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.68,
        (60, 130, 255) if reading.state == "alert" else (240, 240, 240),
        2,
    )
    m = reading.measurement
    hint = (
        f"{m.view} | angle {m.angle:.1f} | nose {m.nose_ratio:.2f} | ear {m.ear_ratio:.2f}"
        if m
        else "Waiting for visible landmarks"
    )
    cv2.putText(frame, hint, (14, 61), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (218, 224, 222), 1)
    cv2.putText(
        frame,
        "C: calibrate    Q: quit",
        (12, height - 15),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (245, 245, 245),
        1,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--camera", type=int, default=0)
    source.add_argument("--video", type=Path)
    parser.add_argument(
        "--model", type=Path, default=ROOT / ".runtime/models/pose_landmarker_lite.task"
    )
    parser.add_argument(
        "--headless", action="store_true", help="Process a file and print aggregate counts."
    )
    parser.add_argument(
        "--calibrate-at",
        type=float,
        metavar="SECONDS",
        help="Attempt a reference on the first video frame at or after this time.",
    )
    args = parser.parse_args()
    if args.headless and not args.video:
        parser.error("Headless mode requires a video file")
    if args.calibrate_at is not None and (
        not args.video or not math.isfinite(args.calibrate_at) or args.calibrate_at < 0
    ):
        parser.error("--calibrate-at requires a video and a nonnegative finite time")
    spec = json.loads((ROOT / "config/models.json").read_text())["pose_lite"]
    if (
        not args.model.is_file()
        or hashlib.sha256(args.model.read_bytes()).hexdigest() != spec["sha256"]
    ):
        parser.error("Use the verified pose_lite model from scripts/fetch_models.py")
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python
    from mediapipe.tasks.python import vision

    cap = cv2.VideoCapture(str(args.video) if args.video else args.camera)
    states = Counter()
    window_open = False
    try:
        if not cap.isOpened():
            raise SystemExit("Could not open the selected image source")
        fps = cap.get(cv2.CAP_PROP_FPS)
        if args.video and not (math.isfinite(fps) and fps > 0):
            raise SystemExit("Cannot establish the input video's sampling rate")
        opts = vision.PoseLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=str(args.model)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=2,
            min_pose_detection_confidence=0.4,
            min_pose_presence_confidence=0.4,
            min_tracking_confidence=0.4,
        )
        monitor = PostureMonitor()
        start = time.monotonic()
        last = -1
        count = 0
        calibrate = False
        at = args.calibrate_at
        if not args.headless:
            cv2.namedWindow("Real-Time Posture Monitor", cv2.WINDOW_NORMAL)
            window_open = True
            cv2.resizeWindow("Real-Time Posture Monitor", 960, 720)
        with vision.PoseLandmarker.create_from_options(opts) as detector:
            while True:
                ok, frame = cap.read()
                if not ok:
                    if not count or not args.video:
                        raise SystemExit("Image source stopped returning frames")
                    break
                if args.video:
                    t = cap.get(cv2.CAP_PROP_POS_MSEC)
                    if not math.isfinite(t) or t <= last:
                        t = count * 1000 / fps
                else:
                    t = (time.monotonic() - start) * 1000
                stamp = max(last + 1, round(t))
                last = stamp
                frame = cv2.flip(frame, 1)
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = detector.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), stamp
                )
                sample = Observation.model_validate(
                    observation(result, frame, stamp / 1000, count, "monitor-input")
                    | {"captured_ms": stamp}
                )
                if at is not None and stamp >= at * 1000:
                    calibrate = True
                    at = None
                reading = monitor.read(sample, calibrate=calibrate)
                calibrate = False
                states[reading.state] += 1
                count += 1
                if window_open:
                    paint(cv2, frame, result.pose_landmarks, reading)
                    cv2.imshow("Real-Time Posture Monitor", frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key in (ord("q"), ord("Q")):
                        break
                    calibrate = key in (ord("c"), ord("C"))
    finally:
        cap.release()
        if window_open:
            cv2.destroyAllWindows()
    print(json.dumps({"frames": sum(states.values()), "states": dict(states)}))


if __name__ == "__main__":
    main()
