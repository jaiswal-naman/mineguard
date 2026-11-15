from __future__ import annotations

import asyncio

from app.alerts.base import AlertHandler
from app.core.logging import get_logger
from app.core.violation_checker import ViolationEvent

logger = get_logger(__name__)


def build_handlers(s) -> list[AlertHandler]:
    """The handlers a violation goes to, from the settings ``s``."""
    from app.alerts.db_handler import DatabaseHandler

    handlers: list[AlertHandler] = [DatabaseHandler()]
    if s.SIREN_ENABLED or s.VOICE_ENABLED:
        from app.alerts.sound_handler import SoundHandler

        handlers.append(SoundHandler())
    if s.TELEGRAM_BOT_TOKEN and s.TELEGRAM_CHAT_ID:
        from app.alerts.telegram_handler import TelegramHandler

        handlers.append(TelegramHandler())
    else:
        logger.info("Telegram not configured, skipping alert")
    if s.SENDER_EMAIL:
        from app.alerts.email_handler import EmailHandler

        handlers.append(EmailHandler())
    if s.WEBHOOK_URL:
        from app.alerts.webhook_handler import WebhookHandler

        handlers.append(WebhookHandler(s.WEBHOOK_URL))
    return handlers


class AlertDispatcher:
    def __init__(self, handlers: list[AlertHandler]) -> None:
        self.handlers = handlers

    async def dispatch(self, violation: ViolationEvent) -> None:
        results = await asyncio.gather(
            *[self._run(h, violation) for h in self.handlers],
            return_exceptions=True,
        )
        for handler, result in zip(self.handlers, results):
            if isinstance(result, Exception):
                logger.error("Handler %s raised: %s", handler.handler_type, result)

    async def _run(self, handler: AlertHandler, violation: ViolationEvent) -> bool:
        try:
            success = await handler.send(violation)
            if not success:
                logger.warning("Handler %s reported failure", handler.handler_type)
            return success
        except Exception as exc:
            logger.exception("Handler %s exception: %s", handler.handler_type, exc)
            return False
