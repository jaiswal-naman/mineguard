"""Measure the fire and smoke model on the D-Fire TEST split, which training never saw.

    python scripts/eval_fire.py --root ../data/dfire
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.core.device import resolve_device

REPO = Path(__file__).resolve().parent.parent


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True)
    ap.add_argument("--model", default=str(REPO / "Model" / "fire_smoke.pt"))
    ap.add_argument("--out", default=str(REPO / "runs" / "fire_smoke_eval.json"))
    a = ap.parse_args()

    from ultralytics import YOLO

    yaml = Path(a.root).resolve() / "fire_smoke.yaml"
    m = YOLO(a.model).val(data=str(yaml), split="test", device=resolve_device(), plots=False)
    report = {
        "split": "test",
        "images": int(m.seen) if hasattr(m, "seen") else None,
        "precision": float(m.box.mp),
        "recall": float(m.box.mr),
        "mAP50": float(m.box.map50),
        "mAP50-95": float(m.box.map),
        "per_class_mAP50": {m.names[i]: float(v) for i, v in zip(m.box.ap_class_index, m.box.ap50)},
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
