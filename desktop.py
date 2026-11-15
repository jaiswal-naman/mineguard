"""MineGuard AI as a desktop app: the server runs inside the app and the interface opens in its
own window. Used by the packaged Mac app (PyInstaller) and can be run from source:

    ../.venv/bin/python desktop.py
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

APP_NAME = "MineGuard AI"


def resource(*parts: str) -> str:
    """A file shipped with the app (inside the .app when packaged, the project when not)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return str(base.joinpath(*parts))


def data_dir() -> Path:
    if sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    elif sys.platform.startswith("win"):
        root = Path(os.environ.get("APPDATA", Path.home()))
    else:
        root = Path.home() / ".local" / "share"
    folder = root / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def prepare_environment(data: Path) -> None:
    """Point every path at the app's own files and data folder before the app is imported."""
    defaults = {
        "APP_ENV": "prod",
        "DATABASE_URL": f"sqlite+aiosqlite:///{data / 'mineguard.db'}",
        "FRAMES_DIR": str(data / "violation_frames"),
        "SETTINGS_FILE": str(data / "settings.json"),
        "COUNT_LINES_FILE": str(data / "count_lines.json"),
        "MODEL_PATH": resource("Model", "ppe.pt"),
        "POSE_MODEL_PATH": resource("yolo11n-pose.pt"),
        "FIRE_MODEL_PATH": resource("Model", "fire_smoke.pt"),
        "SIREN_FILE": resource("app", "assets", "siren.wav"),
        "ALERT_COOLDOWN_SECONDS": "60",
    }
    for key, value in defaults.items():
        os.environ.setdefault(key, value)
    os.environ.setdefault("YOLO_CONFIG_DIR", str(data / "ultralytics"))
    os.chdir(data)  # nothing is read from or written to wherever the app was opened


def send_output_to_log(data: Path) -> None:
    """A window app has no terminal: keep everything it prints in a log file."""
    if getattr(sys, "frozen", False) or sys.stdout is None:
        log = open(data / "mineguard.log", "a", buffering=1, encoding="utf-8")
        sys.stdout = sys.stderr = log


def ask_for_camera() -> None:
    """macOS asks for camera access only when the camera is opened on the main thread; the
    server opens cameras on worker threads, so open it once here."""
    if os.environ.get("MINEGUARD_SKIP_CAMERA_CHECK") == "1":
        return
    try:
        import cv2

        camera = cv2.VideoCapture(0)
        camera.release()
    except Exception as exc:  # no camera at all is fine; video files and CCTV still work
        print(f"Camera check: {exc}")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port: int):
    import uvicorn

    from app.main import app

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="info"))
    thread = threading.Thread(target=server.run, name="mineguard-server", daemon=True)
    thread.start()
    return server, thread


def wait_until_ready(url: str, seconds: float = 90) -> bool:
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "/api/v1/health", timeout=2):
                return True
        except Exception:
            time.sleep(0.5)
    return False


def main() -> None:
    data = data_dir()
    send_output_to_log(data)
    prepare_environment(data)
    ask_for_camera()

    port = free_port()
    url = f"http://127.0.0.1:{port}"
    server, thread = start_server(port)

    import webview

    window = webview.create_window(APP_NAME, html=LOADING, width=1440, height=920, min_size=(1000, 680))

    def load_when_ready() -> None:
        if wait_until_ready(url):
            window.load_url(url)
        else:
            window.load_html(FAILED.format(log=data / "mineguard.log"))

    webview.start(load_when_ready)
    server.should_exit = True
    thread.join(timeout=10)


LOADING = """<html><body style="margin:0;height:100vh;display:grid;place-items:center;background:#17191c;
color:#d9d8d4;font:16px -apple-system,Segoe UI,sans-serif"><div style="text-align:center">
<div style="font-size:28px;font-weight:700;color:#fff">MineGuard AI</div>
<div style="margin-top:6px;color:#8d8c88">Starting the safety models…</div></div></body></html>"""

FAILED = """<html><body style="margin:0;height:100vh;display:grid;place-items:center;background:#17191c;
color:#d9d8d4;font:16px -apple-system,Segoe UI,sans-serif"><div style="max-width:560px;text-align:center">
<div style="font-size:24px;font-weight:700;color:#fff">MineGuard AI could not start</div>
<p>Close the app and open it again. If it still fails, send this file to the developer:<br><code>{log}</code></p>
</div></body></html>"""


if __name__ == "__main__":
    main()
