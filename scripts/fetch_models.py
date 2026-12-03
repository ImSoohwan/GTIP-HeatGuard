"""Download the public model files into the models folder (HEATGUARD_MODELS_DIR, default models/).

    uv run python scripts/fetch_models.py            # skip files that already exist
    uv run python scripts/fetch_models.py --force    # download again

The fall-detection weights are not public; copy them into the models folder manually.
"""

import argparse
import shutil
import sys
import urllib.request
from pathlib import Path

from heatguard_core import RuntimePaths

MODELS: dict[str, str] = {
    # Ultralytics YOLO11n (COCO), used for person detection + tracking
    "yolo11n.pt": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
    # MediaPipe Pose Landmarker (lite)
    "pose_landmarker_lite.task": (
        "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
        "pose_landmarker_lite/float16/latest/pose_landmarker_lite.task"
    ),
}


def download(url: str, target: Path) -> None:
    partial = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "heatguard-fetch-models"})
    with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as out:
        shutil.copyfileobj(response, out)
    partial.replace(target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--force", action="store_true", help="download even if the file exists")
    parser.add_argument("--models-dir", type=Path, help="override HEATGUARD_MODELS_DIR")
    args = parser.parse_args()

    models_dir = args.models_dir or RuntimePaths.from_env().models_dir
    models_dir.mkdir(parents=True, exist_ok=True)
    failed = False
    for name, url in MODELS.items():
        target = models_dir / name
        if target.is_file() and not args.force:
            print(f"[skip] {target} (exists)")
            continue
        print(f"[get ] {name} <- {url}")
        try:
            download(url, target)
            print(f"[ ok ] {target} ({target.stat().st_size / 1e6:.1f} MB)")
        except OSError as e:
            failed = True
            print(f"[fail] {name}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
