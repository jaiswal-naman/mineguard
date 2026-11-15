from __future__ import annotations

from types import SimpleNamespace

from app.alerts.dispatcher import build_handlers


def settings(**kw):
    base = dict(
        SIREN_ENABLED=True, VOICE_ENABLED=True, TELEGRAM_BOT_TOKEN="", TELEGRAM_CHAT_ID="",
        SENDER_EMAIL="", WEBHOOK_URL="",
    )
    return SimpleNamespace(**{**base, **kw})


def names(s):
    return [h.handler_type for h in build_handlers(s)]


def test_default_is_database_and_sound_only():
    assert names(settings()) == ["db", "sound"]


def test_telegram_is_added_only_with_token_and_chat_id():
    assert "telegram" in names(settings(TELEGRAM_BOT_TOKEN="123:abc", TELEGRAM_CHAT_ID="-100555"))
    assert "telegram" not in names(settings(TELEGRAM_BOT_TOKEN="123:abc"))
    assert "telegram" not in names(settings(TELEGRAM_CHAT_ID="-100555"))


def test_sound_is_left_out_when_siren_and_voice_are_both_off():
    assert names(settings(SIREN_ENABLED=False, VOICE_ENABLED=False)) == ["db"]


def test_email_and_webhook_still_work():
    assert names(settings(SENDER_EMAIL="a@b.c", WEBHOOK_URL="https://x")) == ["db", "sound", "email", "webhook"]
