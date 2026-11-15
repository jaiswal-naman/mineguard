from __future__ import annotations

import numpy as np

from app.core.device import resolve_device
from app.core.logging import get_logger

logger = get_logger(__name__)


class FireDetector:
    """A second model that sees fire and smoke. Its class names are compared in lower case."""

    def __init__(self, model_path: str, confidence: float = 0.4, imgsz: int = 640) -> None:
        from ultralytics import YOLO

        self.model = YOLO(model_path)
        self.confidence = confidence
        self.imgsz = imgsz
        self.device = resolve_device()
        logger.info("FireDetector loaded: %s (conf=%.2f, device=%s)", model_path, confidence, self.device)

    def detect(self, frame: np.ndarray) -> dict[str, float]:
        """What was seen: {"FIRE": best confidence, "SMOKE": best confidence}."""
        results = self.model(
            frame, conf=self.confidence, imgsz=self.imgsz, device=self.device, verbose=False
        )
        seen: dict[str, float] = {}
        for result in results:
            if result.boxes is None:
                continue
            for box in result.boxes:
                name = str(self.model.names[int(box.cls[0])]).lower()
                kind = "FIRE" if name in ("fire", "flame") else "SMOKE" if name == "smoke" else None
                if kind is not None:
                    seen[kind] = max(seen.get(kind, 0.0), float(box.conf[0]))
        return seen
