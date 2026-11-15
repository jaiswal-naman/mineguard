from __future__ import annotations

import httpx
import pytest

from app.api.routes import telegram
from app.core.config import settings


@pytest.fixture
def fake_telegram(monkeypatch):
    calls = []

    def use(responder):
        def record(request):
            calls.append(request)
            return responder(request)

        monkeypatch.setattr(telegram, "_transport", httpx.MockTransport(record))
        return calls

    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "123:SECRET")
    monkeypatch.setattr(settings, "TELEGRAM_CHAT_ID", "-100555")
    return use


UPDATES = {"ok": True, "result": [
    {"message": {"chat": {"id": -100555, "title": "Gate supervisors", "type": "supergroup"}}},
    {"message": {"chat": {"id": 42, "first_name": "Ramesh", "type": "private"}}},
]}


async def test_find_my_group_lists_groups_only(test_client, fake_telegram):
    fake_telegram(lambda r: httpx.Response(200, json=UPDATES))
    body = (await test_client.get("/api/v1/telegram/chats")).json()
    assert body == {"chats": [{"id": -100555, "title": "Gate supervisors", "type": "supergroup"}]}


async def test_no_group_yet_gives_the_help_text(test_client, fake_telegram):
    fake_telegram(lambda r: httpx.Response(200, json={"ok": True, "result": []}))
    r = await test_client.get("/api/v1/telegram/chats")
    assert r.status_code == 400 and r.json()["detail"] == telegram.NO_GROUP


async def test_a_wrong_token_gives_the_wrong_token_text(test_client, fake_telegram):
    fake_telegram(lambda r: httpx.Response(401, json={"ok": False}))
    for call in (test_client.get("/api/v1/telegram/chats"), test_client.post("/api/v1/telegram/test")):
        r = await call
        assert r.status_code == 400 and r.json()["detail"] == telegram.WRONG_TOKEN


async def test_the_test_message_has_the_exact_text(test_client, fake_telegram):
    calls = fake_telegram(lambda r: httpx.Response(200, json={"ok": True}))
    r = await test_client.post("/api/v1/telegram/test")
    assert r.json() == {"ok": True, "message": "Test message sent. Check the group."}
    assert str(calls[0].url) == "https://api.telegram.org/bot123:SECRET/sendMessage"
    body = calls[0].read().decode()
    assert "-100555" in body
    from urllib.parse import parse_qs
    assert parse_qs(body)["text"] == ["✅ MineGuard AI test message | परीक्षण संदेश"]


async def test_no_token_or_group_asks_for_them_first(test_client, monkeypatch):
    monkeypatch.setattr(settings, "TELEGRAM_BOT_TOKEN", "")
    r = await test_client.post("/api/v1/telegram/test")
    assert r.status_code == 400 and r.json()["detail"] == "Add the bot token and group id first."


async def test_no_internet_gives_the_internet_text(test_client, fake_telegram):
    def down(request):
        raise httpx.ConnectError("no route")

    fake_telegram(down)
    r = await test_client.post("/api/v1/telegram/test")
    assert r.status_code == 400 and r.json()["detail"] == telegram.NO_INTERNET
