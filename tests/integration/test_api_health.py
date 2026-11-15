from __future__ import annotations

import pytest


async def test_health_ok(test_client):
    r = await test_client.get("/api/v1/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "model_loaded" in data
    assert "cameras_active" in data


async def test_metrics_ok(test_client):
    r = await test_client.get("/api/v1/metrics")
    assert r.status_code == 200
    assert "cameras" in r.json()


async def test_take_photo_returns_the_two_saved_pictures(test_client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "FRAMES_DIR", "violation_frames")
    manager = test_client._transport.app.state.camera_manager
    manager.snapshot.return_value = {
        "raw_path": "violation_frames/snapshots/cam2_x_raw.jpg",
        "detected_path": "violation_frames/snapshots/cam2_x_detected.jpg",
    }
    body = (await test_client.post("/api/v1/cameras/2/snapshot")).json()
    assert body["raw_url"] == "/frames/snapshots/cam2_x_raw.jpg"
    assert body["detected_url"] == "/frames/snapshots/cam2_x_detected.jpg"


async def test_take_photo_before_the_camera_has_a_picture_says_so(test_client):
    test_client._transport.app.state.camera_manager.snapshot.return_value = None
    r = await test_client.post("/api/v1/cameras/2/snapshot")
    assert r.status_code == 404
    assert r.json()["detail"] == "The camera is not running yet. Start it and try again."
