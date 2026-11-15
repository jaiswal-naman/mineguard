from __future__ import annotations

from datetime import datetime

from app.core.logging import get_logger

logger = get_logger(__name__)


async def record_crossing(camera_id: int, track_id: int, direction: str) -> None:
    try:
        from app.db.models import Crossing
        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            session.add(
                Crossing(
                    camera_id=camera_id,
                    track_id=track_id,
                    direction=direction,
                    timestamp=datetime.now(),
                )
            )
            await session.commit()
    except Exception as exc:
        logger.error("Could not save a crossing: %s", exc)
