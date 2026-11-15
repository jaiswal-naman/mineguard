from __future__ import annotations

import os
from datetime import datetime

import httpx

from app.alerts.base import AlertHandler
from app.alerts.texts import format_caption
from app.core.config import settings
from app.core.logging import get_logger, quiet_http_loggers
from app.core.violation_checker import ViolationEvent

logger = get_logger(__name__)
quiet_http_loggers()

API = "https://api.telegram.org"
CAPTION_LIMIT = 1024  # Telegram refuses a photo caption longer than this


async def _camera_name_from_db(camera_id: int) -> str:
    try:
        from sqlalchemy import select

        from app.db.models import Camera
        from app.db.session import AsyncSessionLocal

        async with AsyncSessionLocal() as session:
            name = (
                await session.execute(select(Camera.name).where(Camera.id == camera_id))
            ).scalar_one_or_none()
            if name:
                return name
    except Exception as exc:
        logger.warning("Could not look up the camera name: %s", exc)
    return f"Camera {camera_id}"


class TelegramHandler(AlertHandler):
    handler_type = "telegram"

    def __init__(
        self,
        token: str | None = None,
        chat_id: str | None = None,
        camera_name=None,
        transport: httpx.AsyncBaseTransport | None = None,
        now=None,
        timeout: float = 15.0,
    ) -> None:
        self.token = token if token is not None else settings.TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id if chat_id is not None else settings.TELEGRAM_CHAT_ID
        self._camera_name = camera_name or _camera_name_from_db
        self._transport = transport
        self._now = now or datetime.now
        self.timeout = timeout

    async def send(self, violation: ViolationEvent) -> bool:
        if not self.token or not self.chat_id:
            logger.warning("Telegram not configured, skipping alert")
            return False
        try:
            name = await self._camera_name(violation.camera_id)
            caption = format_caption(
                violation.violation_type, name, violation.track_id, self._now()
            )[:CAPTION_LIMIT]
            async with httpx.AsyncClient(timeout=self.timeout, transport=self._transport) as client:
                if violation.frame_path and os.path.exists(violation.frame_path):
                    with open(violation.frame_path, "rb") as f:
                        photo = f.read()
                    response = await client.post(
                        f"{API}/bot{self.token}/sendPhoto",
                        data={"chat_id": self.chat_id, "caption": caption},
                        files={"photo": (os.path.basename(violation.frame_path), photo, "image/jpeg")},
                    )
                else:
                    response = await client.post(
                        f"{API}/bot{self.token}/sendMessage",
                        data={"chat_id": self.chat_id, "text": caption},
                    )
                response.raise_for_status()
            logger.info(
                "Telegram alert sent for camera %d (%s)", violation.camera_id, violation.violation_type
            )
            return True
        except Exception as exc:
            # Never print the address: it contains the bot token.
            logger.error("Telegram alert failed: %s", type(exc).__name__)
            return False
