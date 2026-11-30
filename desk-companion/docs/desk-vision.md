# Desk vision in Alice

Ask Alice “看看桌上有什么” or “Where is marker 4 on my desk?” and open **Desk vision** in the conversation. The camera button beside the composer also opens **Camera & microphone → Desk vision**. Choose the camera, import a photo or video, or try the supplied generated clip. The camera and microphone stay off when the station opens.

The connected desk processes frames in memory. On a paired phone the selected picture travels to that desk. The app shows named objects, marker IDs and positions. **Use result in chat** adds the displayed text to the current draft. Sending the draft uses the ordinary conversation and its configured history policy. Synthetic playback is identified in the text result. Closing the station or hiding the page stops its camera.

**Calibration & tracking** opens Xu Ziqian's station controls for measured layouts, trajectories, recording and the 37-column CSV. The default position is in image pixels. For L measurements, enter the measured distances between marker centres. Strict mode checks the visible squares. Wide-angle mode reports an approximate position in centimetres. The API and the physical CSV fields use millimetres. Marker 4 must be visible for a position. The independent [station, printable markers and setup](../../research/2026-11-24-aruco-localisation/README.md) include instructions for preparing the table.

## Provision a connected desk

From the `desk-companion` directory, include the `tabletop` extra alongside the extras used by that desk. For a standard development checkout:

```sh
uv sync --frozen --extra tabletop
PYTHONPATH=backend .venv/bin/python -m desk.tabletop.weights "${DESK_RUNTIME_DIR:-.runtime}/models"
```

The second command installs the local CPU detector for 17 desktop object classes and checks the published SHA-256. Marker localisation works without the weights. A desk missing OpenCV reports the unavailable component. The model loads on the first object request. The standalone hardware package also supports its original OpenCV version and its own editable example layout.

Explicit source-picker requests can be answered on the connected desk without a model call. For broader questions the existing OpenAI Session can offer the same control through its application Function. Only an authenticated frame request starts recognition. The standard Web and native desk transports use the same recognition code and station UI. The feature issues no motor commands. Measured physical accuracy requires footage from the actual mounted camera and ruler comparisons. [Integration checks](../../output/qa/2026-11-30-alice-desk-vision/verification.md)
