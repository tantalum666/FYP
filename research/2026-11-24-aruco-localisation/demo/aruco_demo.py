"""Five-marker planar localisation demo. Run with Python 3.11 or 3.12."""
import argparse
from collections import Counter, deque
import csv
from datetime import datetime
import json
import math
from pathlib import Path
import time

import cv2
import numpy as np


from app_paths import DEMO
from desk.tabletop.markers import detect, diagonal_centre, locate, locate_image, marker_positions, read_layout, validate_layout


def label(frame, text, y, color=(30, 55, 30)):
    cv2.putText(frame, text, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 4, cv2.LINE_AA)
    cv2.putText(frame, text, (16, y), cv2.FONT_HERSHEY_SIMPLEX, 0.62, color, 1, cv2.LINE_AA)


def camera_view(frame, markers, result):
    display = frame.copy()
    if markers:
        cv2.aruco.drawDetectedMarkers(display, [c.reshape(1, 4, 2) for _, c in markers],
                                     np.array([[i] for i, _ in markers], np.int32))
    label(display, f"IDs {result['ids']}   {result['status']}", 27)
    if result["pose"] is not None:
        x, y, angle = result["pose"]
        label(display, f"ID4   X {x:.1f} mm   Y {y:.1f} mm   heading {angle:.1f} deg", 54)
    else:
        label(display, "Position unavailable in this frame", 54, (20, 20, 185))
    return display


def table_view(cfg, result, trail):
    width, depth = cfg["table_width_mm"], cfg["table_depth_mm"]
    scale = min(840 / width, 430 / depth)
    image = np.full((540, 960, 3), 246, np.uint8)
    def point(x, y):
        return (int(55 + x * scale), int(470 - y * scale))
    cv2.rectangle(image, point(0, 0), point(width, depth), (90, 120, 100), 2)
    for key, (x, y) in cfg["reference_centres_mm"].items():
        cv2.circle(image, point(x, y), 6, (150, 70, 30), -1)
        cv2.putText(image, key, point(x+12, y-25), cv2.FONT_HERSHEY_SIMPLEX, .55, (90, 60, 30), 1)
    for first, second in zip(trail, list(trail)[1:]):
        if first is not None and second is not None:
            cv2.line(image, point(*first), point(*second), (165, 170, 165), 2)
    if result["pose"] is not None:
        x, y, angle = result["pose"]
        theta = math.radians(angle)
        cv2.circle(image, point(x, y), 8, (40, 140, 30), -1)
        cv2.arrowedLine(image, point(x, y), point(x+60*math.sin(theta), y+60*math.cos(theta)), (30, 80, 210), 3)
    label(image, f"TABLE MAP   {width:g} x {depth:g} mm   {result['status']}", 28)
    label(image, "Origin: near-left. X right, Y away. Heading: 0 away, 90 right.", 502)
    label(image, "Grey line: observed movement history. Q quit; S save evidence.", 527)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="0", help="Camera index (0/1) or a saved video file")
    parser.add_argument("--layout", type=Path, default=DEMO / "layout.json")
    parser.add_argument("--output", type=Path, default=Path("runs"))
    parser.add_argument("--headless", action="store_true", help="Process a recording without display windows")
    parser.add_argument("--max-frames", type=int, default=0)
    args = parser.parse_args()
    cfg = read_layout(args.layout)
    source = int(args.source) if args.source.isdecimal() else args.source
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        raise SystemExit("Cannot open source. Check camera permission/index or the video path.")
    if isinstance(source, int):
        capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
        capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    output = args.output / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output.mkdir(parents=True)
    (output / "layout_used.json").write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
    trail, counts, frames, full_ids = deque(maxlen=4000), Counter(), 0, 0
    input_fps = capture.get(cv2.CAP_PROP_FPS)
    started = time.monotonic()
    actual_size = None
    preview = overview = None
    try:
        with (output / "positions.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["frame", "source_time_s", "ids", "status", "x_mm", "y_mm", "heading_deg"])
            while not args.max_frames or frames < args.max_frames:
                ok, frame = capture.read()
                if not ok:
                    break
                frames += 1
                actual_size = [frame.shape[1], frame.shape[0]]
                markers = detect(frame, detector)
                result = locate(markers, cfg)
                counts[result["status"]] += 1
                full_ids += all(i in result["ids"] for i in range(5))
                source_time = ""
                if isinstance(source, int):
                    source_time = time.monotonic()-started
                elif input_fps > 0:
                    source_time = (frames-1)/input_fps
                pose = result["pose"]
                writer.writerow([frames, source_time, " ".join(map(str, result["ids"])), result["status"], *(pose or ["", "", ""])])
                trail.append(pose[:2] if pose else None)
                preview, overview = camera_view(frame, markers, result), table_view(cfg, result, trail)
                if args.headless:
                    continue
                cv2.imshow("Camera: marker detection", preview)
                cv2.imshow("Table: measured position", overview)
                key = cv2.waitKey(1) & 0xFF
                if key in (27, ord("q")):
                    break
                if key == ord("s"):
                    cv2.imwrite(str(output/f"camera_{frames:05d}.png"), preview)
                    cv2.imwrite(str(output/f"table_{frames:05d}.png"), overview)
    except KeyboardInterrupt:
        pass
    finally:
        capture.release()
        if not args.headless:
            cv2.destroyAllWindows()
    elapsed = time.monotonic()-started
    summary = {"frames": frames, "all_five_visible_frames": full_ids,
               "all_five_visible_fraction": full_ids/frames if frames else None,
               "status_frames": dict(counts), "processing_fps": frames/elapsed,
               "actual_frame_size": actual_size, "opencv_version": cv2.__version__,
               "plane_assumption": "All five marker faces at the same height; uncorrected lens distortion.",
               "source": args.source}
    (output/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    if preview is not None:
        cv2.imwrite(str(output/"last_camera.png"), preview)
        cv2.imwrite(str(output/"last_table.png"), overview)
    print(f"Saved {frames} frames of results to {output.resolve()}")
    if frames == 0:
        raise SystemExit("No frames were read. Check your source and repeat the test.")


if __name__ == "__main__":
    main()
