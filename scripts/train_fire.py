"""Train the fire and smoke model on the D-Fire dataset (CC0) and save it as Model/fire_smoke.pt.

D-Fire as YOLO folders: <root>/dfire_yolo/{train,val,test}/{images,labels}; classes 0=smoke, 1=fire.

    python scripts/train_fire.py --root ../data/dfire --epochs 20 --fraction 0.3
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from app.core.device import resolve_device

REPO = Path(__file__).resolve().parent.parent


def write_yaml(root: Path) -> Path:
    data = root / "dfire_yolo"
    yaml = root / "fire_smoke.yaml"
    yaml.write_text(
        f"path: {data}\ntrain: train/images\nval: val/images\ntest: test/images\n"
        "names:\n  0: smoke\n  1: fire\n"
    )
    return yaml


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", required=True, help="folder that holds dfire_yolo/")
    ap.add_argument("--epochs", type=int, default=20)
    ap.add_argument("--fraction", type=float, default=1.0, help="share of the training images to use (0 to 1)")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--base", default="yolo11n.pt")
    a = ap.parse_args()

    from ultralytics import YOLO

    yaml = write_yaml(Path(a.root).resolve())
    model = YOLO(a.base)
    results = model.train(
        data=str(yaml), epochs=a.epochs, fraction=a.fraction, imgsz=a.imgsz, batch=a.batch,
        device=resolve_device(), project=str(REPO / "runs"), name="fire_smoke", exist_ok=True,
        workers=4, patience=5, plots=False,  # plots fetch a font from GitHub; not needed
    )
    best = Path(results.save_dir) / "weights" / "best.pt"
    target = REPO / "Model" / "fire_smoke.pt"
    shutil.copy(best, target)
    print(f"saved {target}")


if __name__ == "__main__":
    main()
