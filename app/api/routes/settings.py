from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Request

from app.core import runtime_settings
from app.core.config import settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings():
    return runtime_settings.public_view(settings)


@router.put("")
async def put_settings(request: Request, updates: dict = Body(...)):
    updates = dict(updates)
    clear_telegram = bool(updates.pop("clear_telegram", False))
    # An empty token box means "keep the token I already saved", unless asked to clear it
    if updates.get("TELEGRAM_BOT_TOKEN", None) == "" and not clear_telegram:
        updates.pop("TELEGRAM_BOT_TOKEN")
    if clear_telegram:
        updates["TELEGRAM_BOT_TOKEN"] = ""
    try:
        runtime_settings.apply_updates(updates, settings)
    except runtime_settings.SettingsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    manager = getattr(request.app.state, "camera_manager", None)
    if manager is not None and hasattr(manager, "apply_settings"):
        manager.apply_settings()
    return runtime_settings.public_view(settings)
