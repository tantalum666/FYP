import os
import time
import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import numpy as np

# 0 = built-in webcam; later replace with ESP32-CAM stream URL, e.g., "http://192.0.2.1:81/stream"
STREAM_URL = 0
MODEL_PATH = os.path.join(os.path.dirname(__file__), "pose_landmarker_lite.task")

DISPLAY_WIDTH = 960
DISPLAY_HEIGHT = 720

if not os.path.exists(MODEL_PATH):
  raise FileNotFoundError(
      f"Model file not found: {MODEL_PATH}\nPlease download"
      " pose_landmarker_lite.task and place it in the current folder."
  )

base_options = python.BaseOptions(model_asset_path=MODEL_PATH)
options = vision.PoseLandmarkerOptions(
    base_options=base_options,
    running_mode=vision.RunningMode.VIDEO,
    num_poses=1,
    min_pose_detection_confidence=0.4,
    min_pose_presence_confidence=0.4,
    min_tracking_confidence=0.4,
)

# Main connections among the 33 MediaPipe Pose landmarks
POSE_CONNECTIONS = [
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
    (7, 11),
    (8, 12),
]

# Sensitivity and timing parameters (tuned slightly less sensitive)
ANGLE_OFFSET_THRESH = (
    11.0  # Degrees above calibrated baseline angle for neck tilt / lean
)
NOSE_RATIO_OFFSET_THRESH = (
    0.08  # Increase in nose-to-shoulder ratio for head down (larger = less
          # sensitive)
)
EAR_DY_DROP_RATIO = (
    0.14  # Relative drop in ear-to-shoulder vertical distance for head down
)
ALERT_SECONDS = 3.0  # Seconds of bad posture before triggering ALERT


def calc_neck_angle(ear, shoulder):
  # Angle (in degrees) between the ear-to-shoulder line and the vertical axis
  dx = abs(ear[0] - shoulder[0])
  dy = max(abs(ear[1] - shoulder[1]), 1e-5)
  return float(np.degrees(np.arctan2(dx, dy)))


def valid_pt(pt):
  return 0.0 <= pt.x <= 1.0 and 0.0 <= pt.y <= 1.0


def draw_skeleton(frame, landmarks, w, h):
  points = []
  for lm in landmarks:
    px = int(lm.x * w)
    py = int(lm.y * h)
    points.append((px, py))

  for start_idx, end_idx in POSE_CONNECTIONS:
    if start_idx < len(points) and end_idx < len(points):
      cv2.line(frame, points[start_idx], points[end_idx], (0, 255, 255), 2)

  for px, py in points:
    cv2.circle(frame, (px, py), 4, (0, 255, 0), -1)


def main():
  cap = cv2.VideoCapture(STREAM_URL)
  baseline_angle = None
  baseline_nose_ratio = None
  baseline_ear_dy_ratio = None
  bad_posture_start = None
  start_time = time.time()

  window_name = "Real-Time Posture Monitor"
  cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
  cv2.resizeWindow(window_name, DISPLAY_WIDTH, DISPLAY_HEIGHT)

  with vision.PoseLandmarker.create_from_options(options) as landmarker:
    while cap.isOpened():
      ret, frame = cap.read()
      if not ret:
        print("Failed to read frame from camera. Check permissions or stream.")
        break

      # Mirror horizontally for a natural mirror view
      frame = cv2.flip(frame, 1)
      h, w, _ = frame.shape

      rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
      mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

      timestamp_ms = int((time.time() - start_time) * 1000)
      result = landmarker.detect_for_video(mp_image, timestamp_ms)

      current_angle = None
      current_nose_ratio = None
      current_ear_dy_ratio = None
      is_bad = False
      no_pose_detected = False
      posture_reason = ""

      is_calibrated = (
          baseline_angle is not None
          and baseline_nose_ratio is not None
          and baseline_ear_dy_ratio is not None
      )

      if result.pose_landmarks and len(result.pose_landmarks) > 0:
        lm = result.pose_landmarks[0]

        # 0: nose, 7: left ear, 8: right ear, 11: left shoulder, 12: right shoulder
        nose = lm[0]
        l_ear = lm[7]
        r_ear = lm[8]
        l_sh = lm[11]
        r_sh = lm[12]

        left_ok = valid_pt(l_ear) and valid_pt(l_sh)
        right_ok = valid_pt(r_ear) and valid_pt(r_sh)

        if left_ok and right_ok:
          ear_pt = np.array(
              [(l_ear.x + r_ear.x) * 0.5 * w, (l_ear.y + r_ear.y) * 0.5 * h]
          )
          sh_pt = np.array(
              [(l_sh.x + r_sh.x) * 0.5 * w, (l_sh.y + r_sh.y) * 0.5 * h]
          )
          sh_width = max(abs(l_sh.x - r_sh.x) * w, 20.0)
        elif left_ok:
          ear_pt = np.array([l_ear.x * w, l_ear.y * h])
          sh_pt = np.array([l_sh.x * w, l_sh.y * h])
          sh_width = max(abs(l_sh.x - nose.x) * w * 2.0, 20.0)
        elif right_ok:
          ear_pt = np.array([r_ear.x * w, r_ear.y * h])
          sh_pt = np.array([r_sh.x * w, r_sh.y * h])
          sh_width = max(abs(r_sh.x - nose.x) * w * 2.0, 20.0)
        else:
          ear_pt, sh_pt, sh_width = None, None, None

        nose_pt = np.array([nose.x * w, nose.y * h])

        if ear_pt is not None and sh_pt is not None and sh_width is not None:
          current_angle = calc_neck_angle(ear_pt, sh_pt)
          current_nose_ratio = (nose_pt[1] - sh_pt[1]) / sh_width
          current_ear_dy_ratio = abs(ear_pt[1] - sh_pt[1]) / sh_width

          if is_calibrated:
            angle_thresh = baseline_angle + ANGLE_OFFSET_THRESH
            nose_thresh = baseline_nose_ratio + NOSE_RATIO_OFFSET_THRESH
            ear_dy_thresh = baseline_ear_dy_ratio * (1.0 - EAR_DY_DROP_RATIO)

            tilt_bad = current_angle > angle_thresh
            nod_by_nose = current_nose_ratio > nose_thresh
            nod_by_ear = current_ear_dy_ratio < ear_dy_thresh
            nod_bad = nod_by_nose or nod_by_ear

            if tilt_bad or nod_bad:
              is_bad = True
              if tilt_bad and nod_bad:
                posture_reason = "Tilt + Head Down"
              elif nod_bad:
                posture_reason = "Head Down"
              else:
                posture_reason = "Neck Tilt"
        else:
          no_pose_detected = True

        draw_skeleton(frame, lm, w, h)
      else:
        no_pose_detected = True

      now = time.time()
      if is_bad:
        if bad_posture_start is None:
          bad_posture_start = now
        elapsed = now - bad_posture_start
        if elapsed >= ALERT_SECONDS:
          status_text = f"ALERT! {posture_reason} ({elapsed:.1f}s)"
          box_color = (0, 0, 220)
        else:
          status_text = f"Checking {posture_reason} ({elapsed:.1f}s)"
          box_color = (0, 165, 255)
      else:
        bad_posture_start = None
        if no_pose_detected:
          status_text = "No Pose Detected"
          box_color = (160, 160, 160)
        elif not is_calibrated:
          status_text = "Press [C] to Calibrate"
          box_color = (220, 180, 0)
        else:
          status_text = "Good Posture"
          box_color = (0, 180, 0)

      cv2.rectangle(frame, (12, 12), (540, 102), (25, 25, 25), -1)
      cv2.putText(
          frame,
          status_text,
          (22, 46),
          cv2.FONT_HERSHEY_SIMPLEX,
          0.75,
          box_color,
          2,
      )

      if (
          current_angle is not None
          and current_nose_ratio is not None
          and current_ear_dy_ratio is not None
      ):
        cal_tag = "CAL" if is_calibrated else "UNCAL"
        info_line = (
            f"[{cal_tag}] Ang:{current_angle:.1f} |"
            f" Nod:{current_nose_ratio:.2f} | EarDy:{current_ear_dy_ratio:.2f}"
        )
      else:
        info_line = "Waiting for body landmarks..."

      cv2.putText(
          frame,
          info_line,
          (22, 80),
          cv2.FONT_HERSHEY_SIMPLEX,
          0.55,
          (230, 230, 230),
          1,
      )

      cv2.putText(
          frame,
          "Press [C] to calibrate | [Q] to quit",
          (12, h - 15),
          cv2.FONT_HERSHEY_SIMPLEX,
          0.55,
          (255, 255, 255),
          1,
      )

      cv2.imshow(window_name, frame)

      key = cv2.waitKey(1) & 0xFF
      if key == ord("q"):
        break
      elif (
          key == ord("c")
          and current_angle is not None
          and current_nose_ratio is not None
          and current_ear_dy_ratio is not None
      ):
        baseline_angle = current_angle
        baseline_nose_ratio = current_nose_ratio
        baseline_ear_dy_ratio = current_ear_dy_ratio
        print(
            f"Calibrated -> Angle: {baseline_angle:.1f}, NodRatio:"
            f" {baseline_nose_ratio:.3f}, EarDyRatio:"
            f" {baseline_ear_dy_ratio:.3f}"
        )

  cap.release()
  cv2.destroyAllWindows()


if __name__ == "__main__":
  main()