"""Measure the PPE detector the app uses on a public dataset it was not tuned on.

The Ultralytics Construction-PPE dataset (CC BY 4.0) names its classes differently, so its labels
are rewritten to the app model's class ids first; classes the model does not have are dropped.

    python scripts/eval_ppe.py --root ../data/cppe
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# dataset class name -> app model class name
NAME_MAP = {
    "helmet": "Hardhat", "no_helmet": "NO-Hardhat", "vest": "Safety Vest",
    "no_vest": "NO-Safety Vest", "Person": "Person",
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", required=True, help="folder holding construction-ppe/ (images, labels, data.yaml)")
    ap.add_argument("--model", default=str(REPO / "Model" / "ppe.pt"))
    ap.add_argument("--out", default=str(REPO / "runs" / "ppe_eval"))
    a = ap.parse_args()

    import yaml
    from ultralytics import YOLO

    root = Path(a.root).resolve()
    src = next(root.rglob("*.yaml"))
    spec = yaml.safe_load(src.read_text())
    names = spec["names"]
    names = names if isinstance(names, dict) else dict(enumerate(names))
    base = Path(spec.get("path", "."))
    if not base.is_absolute():
        base = (src.parent / base).resolve()
    if not (base / spec["val"]).exists():  # the zip's "path" names the folder the yaml already sits in
        base = src.parent

    model = YOLO(a.model)
    model_ids = {v: k for k, v in model.names.items()}
    remap = {int(k): model_ids[NAME_MAP[v]] for k, v in names.items() if v in NAME_MAP}

    out_data = Path(a.out) / "dataset"
    shutil.rmtree(out_data, ignore_errors=True)
    val_rel = spec["val"]
    img_dir = (base / val_rel).resolve()
    lbl_dir = Path(str(img_dir).replace("/images", "/labels"))
    (out_data / "images").mkdir(parents=True)
    (out_data / "labels").mkdir(parents=True)
    n_img = n_box = 0
    for img in sorted(img_dir.iterdir()):
        if img.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        (out_data / "images" / img.name).symlink_to(img)
        lines = []
        lbl = lbl_dir / (img.stem + ".txt")
        if lbl.exists():
            for row in lbl.read_text().splitlines():
                parts = row.split()
                if parts and int(parts[0]) in remap:
                    lines.append(" ".join([str(remap[int(parts[0])])] + parts[1:]))
        (out_data / "labels" / (img.stem + ".txt")).write_text("\n".join(lines) + ("\n" if lines else ""))
        n_img += 1
        n_box += len(lines)
    data_yaml = Path(a.out) / "eval.yaml"
    data_yaml.write_text(yaml.safe_dump({"path": str(out_data), "train": "images", "val": "images",
                                         "names": dict(model.names)}))
    print(f"{n_img} images, {n_box} boxes after remapping {sorted(remap)}")

    from app.core.device import resolve_device
    m = model.val(data=str(data_yaml), split="val", imgsz=640, device=resolve_device(), plots=True,
                  project=str(Path(a.out)), name="val", exist_ok=True)
    per_class = {m.names[int(i)]: {"AP50": float(ap50), "AP50-95": float(ap)}
                 for i, ap50, ap in zip(m.box.ap_class_index, m.box.ap50, m.box.ap)}
    report = {"dataset": "Ultralytics Construction-PPE (val split, remapped)", "images": n_img, "boxes": n_box,
              "precision": float(m.box.mp), "recall": float(m.box.mr), "mAP50": float(m.box.map50),
              "mAP50-95": float(m.box.map), "per_class": per_class, "save_dir": str(m.save_dir)}
    (Path(a.out) / "ppe_eval.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
