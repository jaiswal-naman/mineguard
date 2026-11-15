from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)

# Which side of the line is "inside the mine"; the offsets point from the middle of the line
_SIDE_OFFSET = {"below": (0.0, 0.1), "above": (0.0, -0.1), "left": (-0.1, 0.0), "right": (0.1, 0.0)}


@dataclass
class LineSpec:
    start: tuple[float, float]  # fractions of the frame width and height
    end: tuple[float, float]
    in_side: str = "below"

    def __post_init__(self) -> None:
        if self.in_side not in _SIDE_OFFSET:
            raise ValueError(f"in_side must be one of {sorted(_SIDE_OFFSET)}, not {self.in_side!r}")
        (sx, sy), (ex, ey) = self.start, self.end
        dx, dy = _SIDE_OFFSET[self.in_side]
        if (ex - sx) * dy - (ey - sy) * dx == 0:
            raise ValueError(
                f"in_side {self.in_side!r} lies along the line; use above/below for a flat line "
                "and left/right for an upright one"
            )


def load_count_lines(path: str) -> dict[int, LineSpec]:
    """Read ``count_lines.json``: {"1": {"start": [0.05, 0.6], "end": [0.95, 0.6], "in_side": "below"}}."""
    file = Path(path)
    if not file.exists():
        return {}
    try:
        raw = json.loads(file.read_text())
        return {
            int(camera_id): LineSpec(
                start=tuple(spec["start"]), end=tuple(spec["end"]), in_side=spec.get("in_side", "below")
            )
            for camera_id, spec in raw.items()
        }
    except Exception as exc:
        logger.error("Could not read %s: %s", path, exc)
        return {}


@dataclass
class _Walker:
    side: int = 0  # confirmed side: +1, -1, or 0 when not known yet
    candidate: int = 0
    candidate_frames: int = 0
    last_update: int = 0


@dataclass
class LineCounter:
    """Counts people walking across a line. A walker counts once their feet have stayed on the
    other side for ``confirm_frames`` frames in a row, so a person standing on the line does not
    count again and again."""

    spec: LineSpec
    confirm_frames: int = 3
    max_idle_updates: int = 90
    _walkers: dict[int, _Walker] = field(default_factory=dict)
    _update_no: int = 0

    def _sign(self, x: float, y: float) -> int:
        (sx, sy), (ex, ey) = self.spec.start, self.spec.end
        cross = (ex - sx) * (y - sy) - (ey - sy) * (x - sx)
        return 1 if cross > 0 else -1 if cross < 0 else 0

    @property
    def _in_sign(self) -> int:
        (sx, sy), (ex, ey) = self.spec.start, self.spec.end
        dx, dy = _SIDE_OFFSET[self.spec.in_side]
        return self._sign((sx + ex) / 2 + dx, (sy + ey) / 2 + dy)

    def update(self, feet: dict[int, tuple[float, float]]) -> list[tuple[int, str]]:
        """``feet`` maps a track id to its foot point as fractions of the frame.

        Returns (track id, "in" or "out") for each person who just crossed.
        """
        self._update_no += 1
        crossings: list[tuple[int, str]] = []
        for track_id, (x, y) in feet.items():
            side = self._sign(x, y)
            if side == 0:
                continue
            walker = self._walkers.setdefault(track_id, _Walker())
            walker.last_update = self._update_no
            if side == walker.side:
                walker.candidate, walker.candidate_frames = 0, 0
                continue
            if side == walker.candidate:
                walker.candidate_frames += 1
            else:
                walker.candidate, walker.candidate_frames = side, 1
            if walker.candidate_frames >= self.confirm_frames:
                if walker.side != 0:
                    crossings.append((track_id, "in" if side == self._in_sign else "out"))
                walker.side = side
                walker.candidate, walker.candidate_frames = 0, 0
        for track_id in [
            t for t, w in self._walkers.items() if self._update_no - w.last_update > self.max_idle_updates
        ]:
            del self._walkers[track_id]
        return crossings
