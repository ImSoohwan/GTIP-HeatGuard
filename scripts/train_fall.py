"""Train the YOLO fall-detection model (2 classes, class 0 = fall).

    uv run python scripts/train_fall.py --data D:/datasets/fall/data.yaml
    uv run python scripts/train_fall.py --data data.yaml --epochs 200 --batch 8 --model yolov8s.pt

The dataset is not in the repo. The legacy weights were trained on a mix of these Roboflow
Universe datasets (CC BY 4.0) - keep the attribution when redistributing data or weights:

1. heartbroker, "Fall Down Dataset": https://universe.roboflow.com/heartbroker/fall-down-boaou
2. Jucy, "fall down Dataset": https://universe.roboflow.com/jucy-yz4re/fall-down-70epg
3. white, "fall down Dataset": https://universe.roboflow.com/white-ix4zv/fall-down-itrei

The best weights are copied into the models folder (``HEATGUARD_MODELS_DIR``) as ``--name``.pt;
point ``[fall] model`` in the config at that file.
"""

import argparse
import shutil
import sys
from pathlib import Path

from heatguard_core import RuntimePaths


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train the YOLO fall-detection model.")
    p.add_argument("--data", type=Path, required=True, help="dataset data.yaml (YOLO format)")
    p.add_argument("--model", default="yolov8n.pt", help="starting weights (default: yolov8n.pt)")
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--patience", type=int, default=20, help="early-stopping patience")
    p.add_argument("--device", default="", help="'0' (GPU) or 'cpu'; empty = auto")
    p.add_argument("--runs", type=Path, default=Path("runs"), help="training output folder")
    p.add_argument("--name", default="fall_detection", help="run name and output weights name")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    if not args.data.is_file():
        print(f"data.yaml not found: {args.data}", file=sys.stderr)
        return 2
    from ultralytics import YOLO  # heavy import

    model = YOLO(args.model)
    results = model.train(
        data=str(args.data),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        patience=args.patience,
        device=args.device,
        project=str(args.runs.resolve()),
        name=args.name,
        exist_ok=True,
    )
    best = Path(results.save_dir) / "weights" / "best.pt"
    models_dir = RuntimePaths.from_env().models_dir
    models_dir.mkdir(parents=True, exist_ok=True)
    dest = models_dir / f"{args.name}.pt"
    shutil.copy2(best, dest)
    print(f"training complete: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
