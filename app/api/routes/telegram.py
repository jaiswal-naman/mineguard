from __future__ import annotations

import httpx
from fastapi import APIRouter, HTTPException

from app.core.config import settings
from app.core.logging import quiet_http_loggers

router = APIRouter(prefix="/telegram", tags=["telegram"])
quiet_http_loggers()

API = "https://api.telegram.org"
TEST_TEXT = "✅ MineGuard AI test message | परीक्षण संदेश"
SENT = "Test message sent. Check the group."
WRONG_TOKEN = "Telegram says the token is wrong. Copy it again from @BotFather."
NO_GROUP = "No group found yet. Add the bot to your group, send one message there, then press Find my group again."
NO_INTERNET = "Could not reach Telegram. Check the internet connection."
NOT_SET = "Add the bot token and group id first."
NO_TOKEN = "Add the bot token first."
GROUP_NOT_FOUND = "Telegram could not find that group. Press Find my group and choose it again."

_transport: httpx.AsyncBaseTransport | None = None  # tests put a fake Telegram here


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=15.0, transport=_transport)


@router.get("/chats")
async def chats():
    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        raise HTTPException(status_code=400, detail=NO_TOKEN)
    try:
        async with _client() as client:
            response = await client.get(f"{API}/bot{token}/getUpdates")
    except httpx.HTTPError:
        raise HTTPException(status_code=400, detail=NO_INTERNET) from None
    if response.status_code in (401, 404):
        raise HTTPException(status_code=400, detail=WRONG_TOKEN)
    found: dict[int, dict] = {}
    for update in response.json().get("result", []):
        for field in ("message", "my_chat_member", "channel_post", "edited_message"):
            chat = (update.get(field) or {}).get("chat")
            if chat and chat.get("type") in ("group", "supergroup", "channel"):
                found[chat["id"]] = {"id": chat["id"], "title": chat.get("title", ""), "type": chat["type"]}
    if not found:
        raise HTTPException(status_code=400, detail=NO_GROUP)
    return {"chats": list(found.values())}


@router.post("/test")
async def test_message():
    token, chat_id = settings.TELEGRAM_BOT_TOKEN, settings.TELEGRAM_CHAT_ID
    if not token or not chat_id:
        raise HTTPException(status_code=400, detail=NOT_SET)
    try:
        async with _client() as client:
            response = await client.post(
                f"{API}/bot{token}/sendMessage", data={"chat_id": chat_id, "text": TEST_TEXT}
            )
    except httpx.HTTPError:
        raise HTTPException(status_code=400, detail=NO_INTERNET) from None
    if response.status_code in (401, 404):
        raise HTTPException(status_code=400, detail=WRONG_TOKEN)
    if response.status_code == 400:
        raise HTTPException(status_code=400, detail=GROUP_NOT_FOUND)
    if response.status_code >= 300:
        raise HTTPException(status_code=400, detail=NO_INTERNET)
    return {"ok": True, "message": SENT}
