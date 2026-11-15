#!/bin/zsh
# Live demo on this laptop's camera: starts the dashboard at http://localhost:8000,
# switches every other camera off, turns the laptop camera on, and shows alerts here.
# The first time, macOS asks to let Terminal use the camera: press Allow, then run this again.
cd "$(dirname "$0")"

# macOS asks for camera access only when the camera is opened on the main thread,
# so open it once here before the server starts (the server opens it from a worker thread).
echo "Checking camera access (press Allow if macOS asks)..."
../.venv/bin/python - <<'PY'
import time, cv2
for attempt in range(30):
    cam = cv2.VideoCapture(0)
    ok = cam.isOpened() and cam.read()[0]
    cam.release()
    if ok:
        print("Camera access OK.")
        raise SystemExit(0)
    time.sleep(2)
print("No camera access yet. Allow Terminal in System Settings > Privacy & Security > Camera, then run this again.")
raise SystemExit(1)
PY
[ $? -ne 0 ] && exit 1

pkill -f "uvicorn app.main:app" 2>/dev/null
sleep 1
APP_ENV=staging ../.venv/bin/uvicorn app.main:app --port 8000 > /tmp/mine-ppe-server.log 2>&1 &
echo "Starting the dashboard..."
for i in {1..60}; do curl -s -m 1 localhost:8000/api/v1/health >/dev/null && break; sleep 1; done

../.venv/bin/python - <<'PY'
import json, urllib.request
API = "http://localhost:8000/api/v1"
def call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode()}
cams = call("GET", "/cameras")
for c in cams:
    if c["is_running"] and c["source_type"] != "webcam":
        call("POST", f"/cameras/{c['id']}/stop")
cam = next((c for c in cams if c["source_type"] == "webcam" and c["source_uri"] == "0"), None)
if cam is None:
    cam = call("POST", "/cameras", {"name": "Laptop camera", "source_type": "webcam", "source_uri": "0"})
if not cam.get("is_running"):
    result = call("POST", f"/cameras/{cam['id']}/start")
    if "error" in result:
        print("\nThe camera did not open. If macOS asked for camera access, press Allow and run this script again.")
        print("Or: System Settings > Privacy & Security > Camera > switch on Terminal.\n")
        raise SystemExit(1)
print("Laptop camera is on.")
PY
[ $? -ne 0 ] && exit 1
open http://localhost:8000
echo "Dashboard open. Alerts appear below (Ctrl+C stops showing them; the dashboard keeps running)."
tail -f /tmp/mine-ppe-server.log | grep --line-buffered -E "Violation detected|Telegram|Sound|FIRE|SMOKE|ERROR"
