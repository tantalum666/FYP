import base64
import io

import pytest
from fastapi.testclient import TestClient

from desk.app import create_app


def test_camera_frames_require_a_connected_desk_and_current_valid_input(tmp_path):
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    client = TestClient(create_app(tmp_path, password="fixture", scheduler=False))
    headers = {"X-Desk-Request": "1"}

    def frame(image):
        return client.post(
            "/api/desk-vision/frame",
            json={"coordinate_mode": "image", "image": image},
            headers=headers,
        )

    assert frame("").status_code == 401
    client.post(
        "/api/session", json={"username": "owner", "password": "fixture"}, headers=headers
    ).raise_for_status()
    layout = client.get("/api/desk-vision/layout").json()
    assert layout["target_id"] == 4
    assert client.post("/api/desk-vision/layout/validate", json=layout, headers=headers).json() == {
        "valid": True
    }
    assert (
        client.post("/api/desk-vision/layout/validate", json={}, headers=headers).status_code == 422
    )
    assert frame("bad image").status_code == 400
    oversized = io.BytesIO()
    Image.new("L", (4097, 5)).save(oversized, "PNG")
    assert frame(base64.b64encode(oversized.getvalue()).decode()).status_code == 400
    assert (
        client.post("/api/desk-vision/frame", content=b" " * 4_000_001, headers=headers).status_code
        == 413
    )

    image = np.full((120, 160), 255, np.uint8)

    def read():
        ok, png = cv2.imencode(".png", image)
        assert ok
        response = frame(base64.b64encode(png).decode())
        response.raise_for_status()
        return response.json()

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    image[30:90, 50:110] = cv2.aruco.generateImageMarker(dictionary, 4, 60)
    found = read()
    assert found["status"] == "TRACKING" and found["coordinate_units"] == "px"
    assert found["pose"][:2] == pytest.approx([79.5, 59.5], abs=1)
    assert found["semantic_status"] == "unavailable"
    image[:] = 255
    lost = read()
    assert lost["status"] == "TARGET_LOST" and lost["pose"] is None


@pytest.mark.parametrize(
    "message",
    [
        "Remind me tomorrow to scan my desk.",
        "帮我把桌上有哪些物品这句话翻成英文",
        "打开桌面识别，然后给同事发邮件",
        "What was in the photo I sent yesterday?",
    ],
)
def test_source_picker_leaves_unrelated_requests_to_the_session(message):
    from desk.assistant import AssistantMessage
    from desk.tabletop.conversation import direct_offer

    assert direct_offer(AssistantMessage(message=message)) is None
    assert (
        direct_offer(AssistantMessage(message="Open desk vision", attachment_ids=["a" * 32]))
        is None
    )
