from __future__ import annotations

import json
import platform
from pathlib import Path

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/about", tags=["about"])


def _version(module: str) -> str:
    try:
        return __import__(module).__version__
    except Exception:
        return "not installed"


@router.get("")
async def about():
    fire_model = Path(settings.FIRE_MODEL_PATH)
    eval_file = fire_model.with_name("fire_smoke_eval.json")
    fire_eval = None
    if eval_file.exists():
        try:
            fire_eval = json.loads(eval_file.read_text())
        except ValueError:
            fire_eval = None
    return {
        "name": "MineGuard AI",
        "tagline": "Smart Safety Monitoring for Mines",
        "by": "Naman Jaiswal",
        "guide": "Prof. Dr. Falguni Sarkar",
        "fire_model_present": fire_model.exists(),
        "fire_eval": fire_eval,
        "versions": {
            "python": platform.python_version(),
            "ultralytics": _version("ultralytics"),
            "torch": _version("torch"),
            "fastapi": _version("fastapi"),
        },
    }
