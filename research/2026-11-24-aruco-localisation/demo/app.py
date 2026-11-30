"""Local camera/video interface for the existing ArUco localisation engine."""
import argparse
import errno
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
from urllib.request import urlopen
import webbrowser

import cv2

from app_paths import DEMO, STATION
from desk.tabletop.frames import analyze_frame
from desk.tabletop.markers import read_layout
from desk.tabletop.obstacles import ObstacleDetector


ROOT = Path(__file__).resolve().parent
OBSTACLE_DETECTOR = None
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/sample.mp4": ("sample.mp4", "video/mp4"),
    "/l_shape_guide.svg": ("l_shape_guide.svg", "image/svg+xml"),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        if not self.path.startswith("/api/frame"):
            super().log_message(format, *args)

    def json_response(self, status, data):
        payload = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-ArUco-Engine", "local-v1")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        if route == "/api/layout":
            self.json_response(200, read_layout(ROOT/"layout.json"))
            return
        asset = ASSETS.get(route)
        if asset is None:
            self.send_error(404)
            return
        file, content_type = asset
        data = (STATION/file).read_bytes()
        first, last, status = 0, len(data)-1, 200
        requested = self.headers.get("Range")
        if requested:
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", requested)
            if not match or int(match[1]) >= len(data):
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{len(data)}")
                self.end_headers()
                return
            first = int(match[1])
            last = min(int(match[2] or last), last)
            if last < first:
                self.send_error(416)
                return
            status = 206
        payload = data[first:last+1]
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        if status == 206:
            self.send_header("Content-Range", f"bytes {first}-{last}/{len(data)}")
        self.end_headers()
        self.wfile.write(payload)

    def do_POST(self):
        if self.path != "/api/frame":
            self.send_error(404)
            return
        expected_origin = f"http://{self.headers.get('Host')}"
        if self.headers.get("Origin") not in (None, expected_origin):
            self.json_response(403, {"error": "请从本机定位台页面操作。"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4_000_000:
                raise ValueError("图像过大或请求为空。")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError('请求必须是 JSON 对象。')
            result = analyze_frame(payload, OBSTACLE_DETECTOR)
            self.json_response(200, result)
        except (ValueError, KeyError, TypeError, cv2.error) as error:
            self.json_response(400, {"error": str(error)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--open", action="store_true")
    args = parser.parse_args()
    try:
        OBSTACLE_DETECTOR = ObstacleDetector(DEMO / "models" / "yolox_s.onnx")
        print('桌面物品模型已载入。', flush=True)
    except (cv2.error, OSError) as error:
        print('目标检测模型未载入。', str(error), flush=True)
    address = f"http://127.0.0.1:{args.port}"
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        try:
            with urlopen(address+"/api/layout", timeout=2) as response:
                if response.headers.get("X-ArUco-Engine") != "local-v1":
                    raise ValueError("Another program is using this port.")
        except (OSError, ValueError):
            parser.exit(1, "此端口已被其他程序使用，请通过 --port 选择其他端口。\n")
        if args.open:
            webbrowser.open(address)
        parser.exit(0, f"定位台已运行：{address}\n")
    print(f"ArUco 定位台已启动 http://127.0.0.1:{args.port} ，关闭此终端结束服务。", flush=True)
    if args.open:
        webbrowser.open(f"http://127.0.0.1:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
