from __future__ import annotations

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Crossing
from app.db.session import get_db

router = APIRouter(prefix="/headcount", tags=["headcount"])


@router.get("")
async def headcount(camera_id: Optional[int] = None, db: AsyncSession = Depends(get_db)):
    """People who walked in and out today (this computer's local time)."""
    since = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    query = (
        select(Crossing.direction, func.count())
        .where(Crossing.timestamp >= since.replace(tzinfo=None))
        .group_by(Crossing.direction)
    )
    if camera_id is not None:
        query = query.where(Crossing.camera_id == camera_id)
    counts = dict((await db.execute(query)).all())
    entered, left = counts.get("in", 0), counts.get("out", 0)
    return {
        "inside": max(0, entered - left),
        "in": entered,
        "out": left,
        "since": since.isoformat(),
    }
