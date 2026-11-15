from __future__ import annotations

from app.core.config import settings


def resolve_device(name: str | None = None) -> str:
    """'auto' becomes the Mac GPU (mps), an NVIDIA GPU (cuda:0) or cpu."""
    name = (name or settings.DEVICE).lower()
    if name != "auto":
        return name
    try:
        import torch

        if torch.cuda.is_available():
            return "cuda:0"
        if torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass
    return "cpu"
