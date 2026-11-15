from __future__ import annotations

import os

import pytest

from app.core.config import Settings


def test_defaults():
    s = Settings(_env_file=None)  # the code's own defaults, whatever is in a local .env
    assert s.APP_ENV == "dev"
    assert s.DETECTION_CONFIDENCE == 0.5
    assert s.ALERT_COOLDOWN_SECONDS == 60  # mine edition: one alert per worker per minute
    assert s.MODEL_PATH == "Model/ppe.pt"


def test_env_override(monkeypatch):
    monkeypatch.setenv("APP_ENV", "prod")
    monkeypatch.setenv("DETECTION_CONFIDENCE", "0.7")
    monkeypatch.setenv("ALERT_COOLDOWN_SECONDS", "30")
    s = Settings()
    assert s.APP_ENV == "prod"
    assert s.DETECTION_CONFIDENCE == pytest.approx(0.7)
    assert s.ALERT_COOLDOWN_SECONDS == 30


def test_database_url_default():
    s = Settings()
    assert "sqlite" in s.DATABASE_URL


def test_mine_edition_defaults():
    s = Settings(_env_file=None)
    assert s.REQUIRE_VEST is True
    assert s.SIREN_SECONDS == 3 and s.VOICE_NAME == "Lekha"
    assert s.TELEGRAM_BOT_TOKEN == "" and s.TELEGRAM_CHAT_ID == ""
    assert s.NEAR_MACHINE_MARGIN == 0.5
    assert s.FIRE_EVERY_N_FRAMES == 5
