from __future__ import annotations

import asyncio
import sys

from app.alerts.base import AlertHandler
from app.alerts.texts import VOICE_SENTENCE
from app.core.config import settings
from app.core.logging import get_logger
from app.core.violation_checker import ViolationEvent

logger = get_logger(__name__)


class SoundHandler(AlertHandler):
    """Plays a siren and then a Hindi sentence on this computer's speaker.

    ``send`` returns at once and plays in the background, so the camera loop never waits for the
    sound. Only one sound plays at a time; an event that arrives meanwhile is skipped here (it is
    still saved and sent to Telegram).
    """

    handler_type = "sound"

    def __init__(
        self,
        siren_file: str | None = None,
        siren_seconds: int | None = None,
        siren_enabled: bool | None = None,
        voice_enabled: bool | None = None,
        voice_name: str | None = None,
        platform: str | None = None,
    ) -> None:
        self.siren_file = siren_file if siren_file is not None else settings.SIREN_FILE
        self.siren_seconds = siren_seconds if siren_seconds is not None else settings.SIREN_SECONDS
        self.siren_enabled = settings.SIREN_ENABLED if siren_enabled is None else siren_enabled
        self.voice_enabled = settings.VOICE_ENABLED if voice_enabled is None else voice_enabled
        self.voice_name = voice_name if voice_name is not None else settings.VOICE_NAME
        self.platform = platform if platform is not None else sys.platform
        self._playing = False
        self._task: asyncio.Task | None = None

    def _commands(self, violation_type: str) -> list[list[str]] | None:
        """The programs to run, in order; None when this computer has no known sound player."""
        sentence = VOICE_SENTENCE.get(violation_type, "")
        commands: list[list[str]] = []
        if self.platform == "darwin":
            if self.siren_enabled:
                commands.append(["afplay", "-t", str(self.siren_seconds), self.siren_file])
            if self.voice_enabled and sentence:
                commands.append(["say", "-v", self.voice_name, sentence])
        elif self.platform.startswith("linux"):
            if self.siren_enabled:
                commands.append(["aplay", "-q", "-d", str(self.siren_seconds), self.siren_file])
            if self.voice_enabled and sentence:
                commands.append(["espeak-ng", "-v", "hi", sentence])
        else:
            return None
        return commands

    async def send(self, violation: ViolationEvent) -> bool:
        if self._playing:
            logger.info("Sound already playing, skipped")
            return True
        commands = self._commands(violation.violation_type)
        if commands is None:
            logger.warning("No sound player on this computer, sound skipped")
            return False
        if not commands:
            return True
        self._playing = True
        self._task = asyncio.create_task(self._play(commands))
        return True

    async def _play(self, commands: list[list[str]]) -> None:
        try:
            for command in commands:
                process = await asyncio.create_subprocess_exec(
                    *command,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await process.wait()
        except Exception as exc:
            logger.error("Sound failed: %s", exc)
        finally:
            self._playing = False
