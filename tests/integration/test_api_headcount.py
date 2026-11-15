from __future__ import annotations

from datetime import datetime, timedelta

from app.db.models import Camera, Crossing


async def test_headcount_counts_today_only(test_client, db_session):
    db_session.add(Camera(id=1, name="Gate 2", source_type="webcam", source_uri="0"))
    await db_session.commit()
    now = datetime.now()
    yesterday = now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=2)
    rows = [("in", now)] * 3 + [("out", now)] + [("in", yesterday), ("in", yesterday)]
    for i, (direction, when) in enumerate(rows):
        db_session.add(Crossing(camera_id=1, track_id=i, direction=direction, timestamp=when))
    await db_session.commit()

    body = (await test_client.get("/api/v1/headcount")).json()
    assert (body["inside"], body["in"], body["out"]) == (2, 3, 1)
    assert body["since"][:10] == now.strftime("%Y-%m-%d")


async def test_headcount_is_zero_when_nobody_crossed(test_client):
    body = (await test_client.get("/api/v1/headcount")).json()
    assert (body["inside"], body["in"], body["out"]) == (0, 0, 0)


async def test_inside_never_goes_below_zero(test_client, db_session):
    db_session.add(Camera(id=1, name="Gate 2", source_type="webcam", source_uri="0"))
    db_session.add(Crossing(camera_id=1, track_id=1, direction="out", timestamp=datetime.now()))
    await db_session.commit()
    assert (await test_client.get("/api/v1/headcount")).json()["inside"] == 0
