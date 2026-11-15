from __future__ import annotations

from datetime import datetime

import httpx

from app.alerts.telegram_handler import TelegramHandler
from app.alerts.texts import format_caption
from app.core.violation_checker import ViolationEvent

NOW = datetime(2026, 11, 15, 10, 42, 5)


async def gate_2(_camera_id: int) -> str:
    return "Gate 2"


def event(kind="NO-Hardhat", track_id=7, frame_path=None) -> ViolationEvent:
    return ViolationEvent(camera_id=2, violation_type=kind, confidence=0.9, frame_path=frame_path, track_id=track_id)


def handler(responder, token="123:abc", chat="-100555") -> TelegramHandler:
    return TelegramHandler(
        token=token, chat_id=chat, camera_name=gate_2,
        transport=httpx.MockTransport(responder), now=lambda: NOW,
    )


def test_caption_for_no_helmet_is_exact():
    assert format_caption("NO-Hardhat", "Gate 2", 7, NOW) == (
        "🚨 हेलमेट नहीं पहना | No helmet\n"
        "कैमरा | Camera: Gate 2\n"
        "वर्कर | Worker: #7\n"
        "समय | Time: 15 Nov 2026, 10:42:05\n"
        "तुरंत जाँच करें | Please check now"
    )


def test_caption_for_no_vest_and_for_fire():
    assert format_caption("NO-Safety Vest", "Gate 2", 7, NOW).startswith("🚨 जैकेट नहीं पहनी | No safety vest\n")
    fire = format_caption("FIRE", "Conveyor 1", None, NOW)
    assert fire.startswith("🔥 आग दिखी | Fire seen\n") and "Worker" not in fire


async def test_sends_one_photo_with_the_exact_caption(tmp_path):
    frame = tmp_path / "violation.jpg"
    frame.write_bytes(b"\xff\xd8fake-jpeg")
    seen = {}

    def responder(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = request.read()
        return httpx.Response(200, json={"ok": True})

    assert await handler(responder).send(event(frame_path=str(frame))) is True
    assert seen["url"] == "https://api.telegram.org/bot123:abc/sendPhoto"
    body = seen["body"].decode("utf-8", errors="ignore")
    assert "कैमरा | Camera: Gate 2" in body and "-100555" in body and "fake-jpeg" in body


async def test_without_a_frame_it_sends_a_text_message():
    seen = {}

    def responder(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={"ok": True})

    assert await handler(responder).send(event()) is True
    assert seen["url"].endswith("/sendMessage")


async def test_a_401_returns_false_and_does_not_raise():
    assert await handler(lambda r: httpx.Response(401, json={"ok": False})).send(event()) is False


async def test_a_network_error_returns_false_and_does_not_raise():
    def responder(request):
        raise httpx.ConnectError("no internet")

    assert await handler(responder).send(event()) is False


async def test_empty_token_sends_nothing():
    def responder(request):
        raise AssertionError("must not be called")

    assert await handler(responder, token="").send(event()) is False


async def test_the_bot_token_never_reaches_the_log(caplog):
    import logging

    from app.core.logging import configure_root_logger

    configure_root_logger("INFO")
    caplog.set_level(logging.DEBUG, logger="app")
    caplog.set_level(logging.INFO)
    for responder in (lambda r: httpx.Response(200, json={"ok": True}), lambda r: httpx.Response(401)):
        await handler(responder, token="123:SECRET").send(event())
    assert "SECRET" not in caplog.text
