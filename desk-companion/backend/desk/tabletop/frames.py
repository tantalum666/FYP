"""Analyze one supplied image in memory with the hardware team's OpenCV pipeline."""

import base64
from io import BytesIO
import time

import cv2
import numpy as np
from PIL import Image

from .markers import detect, locate, locate_image, marker_positions, validate_layout
from .obstacles import project_obstacles
from .monitoring import (
    desk_region,
    edge_monitor,
    intersects_region,
    change_candidates,
    proximity_monitor,
)


def decode_frame(value, error_message):
    if not isinstance(value, str) or not value:
        raise ValueError(error_message)
    encoded = value.split(",", 1)[-1]
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(BytesIO(raw), formats=("JPEG", "PNG")) as header:
            if max(header.size) > 4096:
                raise ValueError(error_message)
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    except (ValueError, OSError, Image.DecompressionBombError, cv2.error) as exc:
        raise ValueError(error_message) from exc
    if image is None or max(image.shape[:2]) > 4096:
        raise ValueError(error_message)
    return image


def analyze_frame(payload, object_detector=None):
    mode = payload.get("coordinate_mode", "table")
    if mode not in ("image", "table"):
        raise ValueError("请选择像素演示或桌面定位模式。")
    layout = validate_layout(payload["layout"]) if mode == "table" else {}
    image = decode_frame(payload.get("image"), "无法读取图像，或分辨率超过 4096。")
    started = time.perf_counter()
    detector = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50))
    markers = detect(image, detector)
    result = locate_image(markers) if mode == "image" else locate(markers, layout)
    result["coordinate_mode"] = mode
    result["coordinate_units"] = "px" if mode == "image" else "mm"
    result["image_size_px"] = [image.shape[1], image.shape[0]]
    result["marker_positions"] = marker_positions(markers, result, layout)
    result["corners"] = [{"id": i, "points": c.tolist()} for i, c in markers]
    region, region_source = desk_region(
        payload.get("desk_polygon_normalized"), result, layout, image.shape[1], image.shape[0]
    )
    result["desk_polygon_px"] = region.tolist() if region is not None else None
    result["desk_region_source"] = region_source
    result.update(edge_monitor(markers, result, region, image.shape[1], image.shape[0]))
    if region_source == "calibrated_test_area_projection":
        result["edge_message"] = (
            result["edge_message"]
            .replace("桌面范围", "L 形测试区域")
            .replace("桌面边界", "测试区域边界")
            .replace("桌边", "测试区域边界")
        )
    result["obstacles"] = []
    result["obstacle_status"] = "disabled"
    if payload.get("detect_objects", True):
        result["obstacle_status"] = "unavailable"
        if object_detector is not None:
            try:
                confidence = float(payload.get("object_confidence", 0.4))
                if not 0.2 <= confidence <= 0.9:
                    raise ValueError("物品识别置信度应在 0.2 到 0.9 之间。")
                objects = [
                    obj
                    for obj in object_detector.detect(image, confidence)
                    if intersects_region(obj["box_px"], region)
                ]
                result["obstacles"] = project_obstacles(objects, result.get("homography"), layout)
                result["obstacle_status"] = "ready"
            except (cv2.error, ValueError) as error:
                result["obstacle_error"] = str(error)
        else:
            result["obstacle_error"] = "物品模型未载入。"
    result["semantic_status"] = result["obstacle_status"]
    result["generic_status"] = "disabled"
    result["generic_message"] = "未知物品检测已关闭。"
    if payload.get("detect_unknown", False):
        reference = None
        background = payload.get("background_image")
        if background not in (None, ""):
            reference = decode_frame(background, "空桌参考图像无效，请重新记录。")
        changes, state, hint = change_candidates(
            image, reference, region, markers, result["obstacles"]
        )
        result["generic_status"], result["generic_message"] = state, hint
        result["obstacles"] += project_obstacles(changes, result.get("homography"), layout)
        if state in ("ready", "scene_changed"):
            result["obstacle_status"] = "ready"
    result["generic_obstacle_count"] = sum(
        obj.get("source") == "background_difference" for obj in result["obstacles"]
    )
    result.update(proximity_monitor(markers, result["obstacles"], image.shape[1], image.shape[0]))
    result["processing_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return result
