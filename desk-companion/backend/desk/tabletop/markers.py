"""OpenCV ArUco localisation for the Alice desk and the standalone hardware station."""

from collections import Counter
import json
import math
from pathlib import Path

import cv2
import numpy as np


def read_layout(file):
    cfg = json.loads(Path(file).read_text(encoding="utf-8"))
    return validate_layout(cfg)


def validate_layout(cfg):
    references = cfg["reference_centres_mm"]
    if set(references) != {"0", "1", "2", "3"} or cfg["target_id"] != 4:
        raise ValueError("Use reference IDs 0,1,2,3 and target ID 4.")
    xy = np.array([references[str(i)] for i in range(4)], np.float32)
    width, depth = cfg["table_width_mm"], cfg["table_depth_mm"]
    if not (math.isfinite(width) and math.isfinite(depth) and width > 0 and depth > 0):
        raise ValueError("Table dimensions must be positive millimetres.")
    if xy.shape != (4, 2) or not np.isfinite(xy).all():
        raise ValueError("Supply four measured reference centres in millimetres.")
    if not cv2.isContourConvex(xy.reshape(-1, 1, 2)):
        raise ValueError("Reference centres must form a convex 0,1,2,3 outline.")
    if not ((xy >= 0).all() and (xy <= [width, depth]).all()):
        raise ValueError("Reference centres must lie on the configured table.")
    if not isinstance(cfg.get("allow_three_references", False), bool):
        raise ValueError("Three-reference mode must be true or false.")
    if not isinstance(cfg.get("use_id3_reference", False), bool):
        raise ValueError("ID 3 参照开关必须为 true 或 false。")
    side = cfg.get("reference_marker_size_mm", 60)
    if not isinstance(side, (float, int)) or not math.isfinite(side) or side <= 0:
        raise ValueError("Reference black-square size must be positive millimetres.")
    if cfg.get("reference_layout_mode") == "l_shape":
        expected = np.float32([[0, 0], [width, 0], [width, depth], [0, depth]])
        if not np.allclose(xy, expected, atol=0.01) or not cfg.get("allow_three_references", False):
            raise ValueError("L 形记录需要正确的两段间距，请重新保存记录。")
    method = cfg.get("three_reference_method", "projective")
    if method not in ("projective", "affine_approx"):
        raise ValueError("请选择严格三牌或广角近似演示。")
    if method == "affine_approx" and cfg.get("reference_layout_mode") != "l_shape":
        raise ValueError("广角近似演示仅用于 L 形三牌记录。")
    return cfg


def diagonal_centre(corners):
    """A square's physical centre projects to its diagonal intersection."""
    homogeneous = np.column_stack([corners, np.ones(4)])
    point = np.cross(
        np.cross(homogeneous[0], homogeneous[2]), np.cross(homogeneous[1], homogeneous[3])
    )
    if abs(point[2]) < 1e-9:
        raise ValueError("Degenerate marker quadrilateral.")
    return point[:2] / point[2]


def reference_ids(cfg):
    """Legacy L layouts have no measured ID 3 placement until explicitly enabled."""
    if cfg.get("reference_layout_mode") == "l_shape" and not cfg.get("use_id3_reference", False):
        return [0, 1, 2]
    return [0, 1, 2, 3]


def locate(markers, cfg):
    """Recompute the mapping from visible references on each frame."""
    counts = Counter(marker_id for marker_id, _ in markers)
    ids = sorted(counts)
    result = {"ids": ids, "status": "WAITING_REFERENCES", "pose": None}
    l_shape = cfg.get("reference_layout_mode") == "l_shape"
    approximate = l_shape and cfg.get("three_reference_method") == "affine_approx"
    if approximate:
        result["coordinate_quality"] = "approximate"
    eligible_references = reference_ids(cfg)
    required_ids = eligible_references + [4]
    if any(counts[i] > 1 for i in required_ids):
        result["status"] = "DUPLICATE_ID"
        return result
    by_id = dict(markers)
    visible_references = [i for i in eligible_references if i in by_id]
    use_three = len(visible_references) == 3 and cfg.get("allow_three_references", False)
    if len(visible_references) < 4 and not use_three:
        return result
    try:
        pixels = np.array([diagonal_centre(by_id[i]) for i in visible_references], np.float32)
        if not np.isfinite(pixels).all() or not cv2.isContourConvex(pixels.reshape(-1, 1, 2)):
            raise ValueError("Invalid reference layout in the image.")
        if abs(cv2.contourArea(pixels)) < 100:
            raise ValueError("Reference polygon is too small.")
        if approximate:
            # Three centres determine an affine map. With four, least squares
            # keeps the same approximate model instead of switching to perspective.
            basis = pixels - pixels.mean(axis=0)
            if np.linalg.cond(basis) > 30:
                result["geometry_hint"] = "可见参照牌过于接近一条直线，请展开矩形的长边和短边。"
                raise ValueError("三张参照牌过于接近一条直线，请把 L 形的两段展开。")
            world = np.float32([cfg["reference_centres_mm"][str(i)] for i in visible_references])
            design = np.column_stack([pixels, np.ones(len(pixels))])
            affine, _, rank, _ = np.linalg.lstsq(design, world, rcond=None)
            if rank != 3:
                raise ValueError("可见参照牌无法建立二维近似坐标。")
            mapping = np.vstack([affine.T, [0.0, 0.0, 1.0]])
            result["approximation_note"] = (
                "参照牌中心仿射近似；未校正广角畸变和透视误差，不能用于小车自动控制。"
            )
        elif not use_three:
            world = np.float32([cfg["reference_centres_mm"][str(i)] for i in visible_references])
            mapping = cv2.getPerspectiveTransform(pixels, world)
        # In strict L mode the same measured squares must still agree when ID 3 reappears.
        if not approximate and (use_three or l_shape):
            half = cfg.get("reference_marker_size_mm", 60) / 2
            offsets = np.float32([[-half, half], [half, half], [half, -half], [-half, -half]])
            source = np.concatenate([by_id[i] for i in visible_references]).astype(np.float32)
            world = np.concatenate(
                [offsets + cfg["reference_centres_mm"][str(i)] for i in visible_references]
            ).astype(np.float32)
            if use_three:
                mapping, _ = cv2.findHomography(source, world, method=0)
                if mapping is None:
                    raise ValueError("Cannot fit the three reference markers.")
            fitted = cv2.perspectiveTransform(source.reshape(1, -1, 2), mapping)[0]
            residual = float(np.linalg.norm(fitted - world, axis=1).max())
            limit = max(3.0, half * 0.16)
            if math.isfinite(residual):
                result["mapping_error_mm"] = residual
            result["mapping_error_limit_mm"] = limit
            if not math.isfinite(residual) or residual > limit:
                result["geometry_hint"] = (
                    "三牌角点与当前标定不一致。请按纸牌现在的位置填写码中心实测 X/Y，"
                    "不要临时摆牌却沿用默认桌角坐标；同时确认黑框边长、统一朝向及码面同高。"
                )
                if l_shape:
                    result["geometry_hint"] = (
                        "已识别参照牌，但严格厘米换算未通过。广角畸变、角点误差或测量不一致都可能触发；0.5 倍演示可在桌面标定中选择“广角演示（近似）”。"
                    )
                result["geometry_error_code"] = "REFERENCE_CALIBRATION_MISMATCH"
                raise ValueError(
                    "Reference corner fit disagrees with the configured sizes or orientation."
                )
        if not np.isfinite(mapping).all() or np.linalg.matrix_rank(mapping) < 3:
            raise ValueError("Invalid homography.")
    except (ValueError, np.linalg.LinAlgError) as error:
        result["status"] = "INVALID_GEOMETRY"
        result["geometry_error"] = str(error)
        result.setdefault(
            "geometry_hint",
            "参照牌几何无法建立坐标。请检查码中心实测坐标、摆放顺序，并把码平放在同一桌面。",
        )
        return result
    result["homography"] = mapping.tolist()
    result["reference_ids_used"] = visible_references
    result["mapping_mode"] = (
        ("three_centres_affine_approx" if use_three else "four_centres_affine_approx")
        if approximate
        else "three_marker_corners"
        if use_three
        else "four_centres"
    )
    if 4 not in by_id:
        result["status"] = "TARGET_LOST"
        return result
    projected = cv2.perspectiveTransform(by_id[4].reshape(1, 4, 2).astype(np.float32), mapping)[0]
    x, y = projected.mean(axis=0)
    if approximate:
        centre = diagonal_centre(by_id[4])
        x, y = cv2.perspectiveTransform(np.float32([[centre]]), mapping)[0, 0]
    forward = (projected[0] + projected[1]) / 2 - [x, y]
    if not np.isfinite(projected).all() or np.linalg.norm(forward) < 1e-6:
        result["status"] = "INVALID_GEOMETRY"
        return result
    heading = math.degrees(math.atan2(float(forward[0]), float(forward[1]))) % 360
    result["pose"] = [float(x), float(y), heading]
    result["status"] = (
        "TRACKING"
        if 0 <= x <= cfg["table_width_mm"] and 0 <= y <= cfg["table_depth_mm"]
        else "OUTSIDE_TABLE"
    )
    return result


def locate_image(markers):
    """Track ID 4 in image pixels without assuming any physical calibration."""
    counts = Counter(i for i, _ in markers)
    result = {
        "ids": sorted(counts),
        "status": "TARGET_LOST",
        "pose": None,
        "coordinate_mode": "image",
        "coordinate_units": "px",
        "mapping_mode": "image_pixels",
    }
    if counts[4] > 1:
        result["status"] = "DUPLICATE_ID"
        return result
    if counts[4] != 1:
        return result
    corners = dict(markers)[4]
    try:
        centre = diagonal_centre(corners)
        forward = (corners[0] + corners[1]) / 2 - centre
        if not np.isfinite(centre).all() or np.linalg.norm(forward) < 1e-6:
            raise ValueError("Invalid image marker geometry.")
    except ValueError:
        result["status"] = "INVALID_GEOMETRY"
        return result
    heading = math.degrees(math.atan2(float(forward[0]), -float(forward[1]))) % 360
    result["pose"] = [float(centre[0]), float(centre[1]), heading]
    result["status"] = "TRACKING"
    return result


def marker_positions(markers, result, cfg):
    """Report image coordinates separately from calibrated reference positions."""
    counts = Counter(i for i, _ in markers)
    by_id = dict(markers)
    positions = []
    for marker_id in range(5):
        item = {
            "id": marker_id,
            "visible": counts[marker_id] > 0,
            "duplicate": counts[marker_id] > 1,
            "image_px": None,
            "table_mm": None,
            "coordinate_source": (
                "image_pixels"
                if result.get("coordinate_mode") == "image"
                else "calibration"
                if marker_id < 4
                else "vision"
            ),
        }
        unused = marker_id < 4 and marker_id not in reference_ids(cfg)
        if unused:
            item["coordinate_source"] = "not_used"
        if counts[marker_id] == 1:
            try:
                item["image_px"] = np.round(diagonal_centre(by_id[marker_id]), 1).tolist()
            except ValueError:
                pass
            if result.get("homography") is not None:
                if marker_id < 4 and not unused:
                    item["table_mm"] = list(cfg["reference_centres_mm"][str(marker_id)])
                elif marker_id == 4 and result.get("pose") is not None:
                    item["table_mm"] = result["pose"][:2]
                    if result.get("coordinate_quality") == "approximate":
                        item["coordinate_source"] = "approximate_vision"
        positions.append(item)
    return positions


def detect(frame, detector):
    corners, ids, _ = detector.detectMarkers(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    if ids is None:
        return []
    return [(int(marker_id), c.reshape(4, 2)) for marker_id, c in zip(ids.flatten(), corners)]
