import pytest

from desk.posture import Observation
from desk.posture_monitor import PostureMonitor
from scripts.replay_posture import observation
from scripts.evaluate_posture import evaluate


def frame(ms, pose="reference", **changes):
    raw = observation(pose, ms)
    return Observation.model_validate({**raw, "captured_ms": ms, **changes})


def test_short_movement_alert_recovery_and_gap():
    monitor = PostureMonitor()
    assert monitor.read(frame(0), calibrate=True).state == "calibrated"
    assert monitor.read(frame(100, "forward")).state == "checking"
    assert monitor.read(frame(1000)).state == "within_reference"
    for t in (2000, 3000, 4000):
        assert monitor.read(frame(t, "forward")).state == "checking"
    reading = monitor.read(frame(5000, "forward"))
    assert (
        reading.state == "alert" and reading.cues == ("head down",) and reading.elapsed_ms == 3000
    )
    assert monitor.read(frame(9000, "forward")).state == "checking"
    assert monitor.read(frame(8999, "forward")).state == "unknown"
    assert monitor.read(frame(10000)).state == "within_reference"


def test_tilt_and_head_down_can_be_reported_together():
    monitor = PostureMonitor()
    monitor.read(frame(0), calibrate=True)
    for t in (250, 1250, 2250, 3250):
        sample = frame(t, "forward")
        for name in ("left_ear", "right_ear"):
            sample.landmarks[name].x += .12
        result = monitor.read(sample)
    assert result.state == "alert" and result.cues == ("neck tilt", "head down")
    assert monitor.read(frame(3500, "dark")).state == "unknown"
    assert monitor.read(frame(3750, "side")).state == "checking"


def test_confidence_multiple_people_camera_change_and_one_side():
    monitor = PostureMonitor()
    monitor.read(frame(0), calibrate=True)
    x = frame(100)
    x.landmarks["nose"].visibility = 0.02
    assert monitor.read(x, calibrate=True).state == "unknown"
    assert monitor.read(frame(300, person_count=2)).state == "unknown"

    def one(t):
        f = frame(t)
        f.landmarks.pop("right_ear")
        return f

    assert monitor.read(one(400)).state == "needs_reference"
    assert monitor.read(one(500), calibrate=True).measurement.view == "left"
    assert monitor.read(one(600)).state == "within_reference"
    assert monitor.read(frame(700)).state == "needs_reference"
    assert monitor.read(frame(800, camera_id="other")).state == "needs_reference"


def test_replay_comparison_is_opt_in_and_setup_frames_are_excluded():
    rows = []
    for i in range(75):
        phase = ("reference", "forward", "side")[i // 22] if i < 66 else None
        pose = phase or "forward"
        v = frame(i * 250 if phase else 16500 + (i - 66) * 1000, pose)
        rows.append(
            dict(
                participant="generated",
                session="desk",
                source="synthetic",
                split="test",
                calibration_pose=phase,
                expected="forward" if not phase else None,
                observation=v.model_dump(),
            )
        )
    result = evaluate(rows, compare_li=True)
    entry = result["clips"][0]["li_geometric_monitor"]
    assert result["scored_frames"] == sum(entry["scored_state_counts"].values()) == 9
    assert entry["alert_onsets"] == 1 and entry["scored_state_counts"]["alert"] == 6
    assert "li_geometric_monitor" not in evaluate(rows)["clips"][0]
    rows[-1]["source"] = "recorded"
    with pytest.raises(ValueError, match="mix recorded"):
        evaluate(rows, compare_li=True)
