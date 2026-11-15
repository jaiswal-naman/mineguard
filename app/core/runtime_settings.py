"""Settings the operator can change from the Settings page while the app runs.

Only the keys in EDITABLE can be changed. Changes are checked, written onto the running
settings, and saved to SETTINGS_FILE, which is read again at the next start (after .env).
The Telegram token is never returned: only whether it is set and its last four characters.
"""
from __future__ import annotations

import json
from pathlib import Path

from app.core.config import Settings, settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# key: (type, lowest, highest); for text, lowest/highest are lengths
EDITABLE: dict[str, tuple[type, int | None, int | None]] = {
    "REQUIRE_VEST": (bool, None, None),
    "SIREN_ENABLED": (bool, None, None),
    "VOICE_ENABLED": (bool, None, None),
    "NEAR_MACHINE_ENABLED": (bool, None, None),
    "MAN_DOWN_ENABLED": (bool, None, None),
    "FIRE_ENABLED": (bool, None, None),
    "ALERT_COOLDOWN_SECONDS": (int, 10, 3600),
    "VIOLATION_PERSIST_SECONDS": (int, 3, 120),
    "TELEGRAM_BOT_TOKEN": (str, 0, 100),
    "TELEGRAM_CHAT_ID": (str, 0, 100),
}


class SettingsError(ValueError):
    pass


def validate(updates: dict) -> dict:
    clean: dict = {}
    for key, value in updates.items():
        if key not in EDITABLE:
            raise SettingsError(f"Unknown setting: {key}")
        kind, low, high = EDITABLE[key]
        if kind is bool:
            if not isinstance(value, bool):
                raise SettingsError(f"{key} must be true or false")
        elif kind is int:
            if isinstance(value, bool) or not isinstance(value, int):
                raise SettingsError(f"{key} must be a whole number")
            if not (low <= value <= high):
                raise SettingsError(f"{key} must be between {low} and {high}")
        else:
            if not isinstance(value, str):
                raise SettingsError(f"{key} must be text")
            value = value.strip()
            if len(value) > high:
                raise SettingsError(f"{key} is too long")
        clean[key] = value
    return clean


def _path(s: Settings) -> Path:
    return Path(s.SETTINGS_FILE)


def save(s: Settings = settings) -> None:
    data = {key: getattr(s, key) for key in EDITABLE}
    path = _path(s)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2))
    try:
        path.chmod(0o600)  # it holds the Telegram token
    except OSError:
        pass


def apply_updates(updates: dict, s: Settings = settings) -> dict:
    clean = validate(updates)
    for key, value in clean.items():
        setattr(s, key, value)
    save(s)
    return clean


def load_saved(s: Settings = settings) -> None:
    path = _path(s)
    if not path.exists():
        return
    try:
        clean = validate(json.loads(path.read_text()))
    except (SettingsError, ValueError) as exc:
        logger.error("Ignoring %s: %s", path, exc)
        return
    for key, value in clean.items():
        setattr(s, key, value)


def public_view(s: Settings = settings) -> dict:
    token = s.TELEGRAM_BOT_TOKEN or ""
    return {
        "settings": {k: getattr(s, k) for k in EDITABLE if k != "TELEGRAM_BOT_TOKEN"},
        "telegram_token_set": bool(token),
        "telegram_token_hint": token[-4:] if len(token) >= 8 else "",
        "fixed": {
            "NEAR_MACHINE_PERSIST_SECONDS": s.NEAR_MACHINE_PERSIST_SECONDS,
            "MAN_DOWN_PERSIST_SECONDS": s.MAN_DOWN_PERSIST_SECONDS,
            "FIRE_PERSIST_SECONDS": s.FIRE_PERSIST_SECONDS,
            "FIRE_EVERY_N_FRAMES": s.FIRE_EVERY_N_FRAMES,
            "NEAR_MACHINE_MARGIN": s.NEAR_MACHINE_MARGIN,
            "SIREN_SECONDS": s.SIREN_SECONDS,
            "VOICE_NAME": s.VOICE_NAME,
        },
    }
