# PostureMonitor K

Li Wenhua supplied the local MediaPipe webcam monitor, skeleton overlay, keyboard calibration and quit controls. His geometric baseline uses the angle of the ear-to-shoulder vector from vertical, the vertical nose offset divided by shoulder span and the vertical ear-to-shoulder distance divided by the same span. A change exceeding 11 degrees, a nose-offset increase over 0.08, or an ear-height decrease over 14 percent marks a deviation. Three seconds of continuous observed deviation produce a warning. These quantities are camera-plane cues.

From the `desk-companion` folder, install the project's `vision` extra alongside the extras needed by your desk. Provision the existing pinned media asset once with `scripts/fetch_models.py pose_lite`. Start the monitor with:

```sh
.venv/bin/python scripts/posture_monitor.py --camera 0
```

Press C while seated in a comfortable reference position. The next frame establishes a reference when its landmarks are reliable. If that frame cannot be assessed, press C again once the view is clear. Press Q to quit. Opening a different camera or changing resolution requires a new reference. With one visible ear/shoulder pair, calibrate that view before using it. Low-confidence, absent or multiple people suspend assessment and interrupt the warning timer.

For recorded input, use a consented clip. For unattended verification, `--headless` requires a file and prints aggregate state counts. For example:

```sh
.venv/bin/python scripts/posture_monitor.py --video example.mp4 --headless --calibrate-at 1
.venv/bin/python scripts/evaluate_posture.py labelled.jsonl --split test --compare-li --output comparison.json
```

The replay comparison uses the same observation schema, participants and scoring rows as Alice’s existing posture evaluator. Its reference comes from the labelled setup period. It reports state counts and the number of transitions into an alert. Alice’s daily coaching uses its separate three-pose calibration, persistence, cooldown and reassessment. [Evaluation protocol](evaluation.md) · [Source and acceptance](../../output/qa/2026-11-30-li-posture-monitor/verification.md)
