from __future__ import annotations

import json

import pytest

from app.core import runtime_settings
from app.core.config import settings


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    saved = {k: getattr(settings, k) for k in runtime_settings.EDITABLE}
    monkeypatch.setattr(settings, "SETTINGS_FILE", str(tmp_path / "settings.json"))
    yield tmp_path / "settings.json"
    for k, v in saved.items():
        setattr(settings, k, v)


async def test_switching_the_jacket_check_off_applies_and_is_saved(test_client, isolated_settings):
    body = (await test_client.put("/api/v1/settings", json={"REQUIRE_VEST": False})).json()
    assert body["settings"]["REQUIRE_VEST"] is False
    assert settings.REQUIRE_VEST is False
    assert json.loads(isolated_settings.read_text())["REQUIRE_VEST"] is False
    test_client._transport.app.state.camera_manager.apply_settings.assert_called_once()


async def test_the_token_is_never_sent_back(test_client):
    await test_client.put("/api/v1/settings", json={"TELEGRAM_BOT_TOKEN": "123:SECRET"})
    body = (await test_client.get("/api/v1/settings")).json()
    assert body["telegram_token_set"] is True and body["telegram_token_hint"] == "CRET"
    assert "123:SECRET" not in json.dumps(body)


async def test_an_empty_token_keeps_the_saved_one_unless_cleared(test_client):
    await test_client.put("/api/v1/settings", json={"TELEGRAM_BOT_TOKEN": "123:SECRET"})
    await test_client.put("/api/v1/settings", json={"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_CHAT_ID": "-1"})
    assert settings.TELEGRAM_BOT_TOKEN == "123:SECRET"
    await test_client.put("/api/v1/settings", json={"clear_telegram": True})
    assert settings.TELEGRAM_BOT_TOKEN == ""


@pytest.mark.parametrize("bad", [
    {"ALERT_COOLDOWN_SECONDS": -5},
    {"ALERT_COOLDOWN_SECONDS": "60"},
    {"REQUIRE_VEST": "no"},
    {"COLOR": "red"},
])
async def test_bad_values_are_refused_and_nothing_changes(test_client, bad):
    before = settings.ALERT_COOLDOWN_SECONDS, settings.REQUIRE_VEST
    response = await test_client.put("/api/v1/settings", json=bad)
    assert response.status_code == 422
    assert (settings.ALERT_COOLDOWN_SECONDS, settings.REQUIRE_VEST) == before


def test_saved_settings_are_read_back_at_start(isolated_settings):
    isolated_settings.write_text(json.dumps({"REQUIRE_VEST": False, "ALERT_COOLDOWN_SECONDS": 120}))
    runtime_settings.load_saved(settings)
    assert settings.REQUIRE_VEST is False and settings.ALERT_COOLDOWN_SECONDS == 120


def test_a_broken_settings_file_is_ignored(isolated_settings):
    isolated_settings.write_text("{ not json")
    before = settings.REQUIRE_VEST
    runtime_settings.load_saved(settings)
    assert settings.REQUIRE_VEST == before


async def test_about_names_the_project_and_the_guide(test_client):
    body = (await test_client.get("/api/v1/about")).json()
    assert body["name"] == "MineGuard AI"
    assert body["by"] == "Naman Jaiswal" and body["guide"] == "Prof. Dr. Falguni Sarkar"
