"""Standalone fall-model demo: raw per-frame "fall" boxes on a webcam, video, image or folder.

    uv run python mvp/run_fall.py                                    # webcam 0
    uv run python mvp/run_fall.py --source clip.mp4 --every-frame --no-window --record out.mp4
    uv run python mvp/run_fall.py --source samples/ --record out/    # images: annotated copies
    uv run python mvp/run_fall.py --conf 0.5 --all-classes

Keys: q / Esc quit (images: any key for the next one).

This is the model only. Confirmation over time and alerting are done by Shaun's worker
(apps/worker in gtip-2026-wbgt); nothing here raises an alert. Weights are not public: copy them
into the models folder (default name: see FallConfig.model).
"""

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import DemoOutput, RatePacer, add_source_args, camera_config, runtime_paths  # noqa: E402

from heatguard_core import CameraState, Detection, SystemClock  # noqa: E402
from heatguard_vision.camera import open_source  # noqa: E402
from heatguard_vision.fall import FallConfig, YoloFallModel, fall_detections  # noqa: E402
from heatguard_vision.models import resolve_model  # noqa: E402
from heatguard_viz.overlays.camera import draw_falls  # noqa: E402

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}
OTHER = (60, 200, 60)


def draw(image: np.ndarray, detections: list[Detection], config: FallConfig, all_classes: bool):
    falls = fall_detections(detections, config.fall_class_id)
    if all_classes:
        for d in detections:
            if d.class_id != config.fall_class_id:
                x1, y1, x2, y2 = d.box
                cv2.rectangle(image, (x1, y1), (x2, y2), OTHER, 2)
                label = f"class {d.class_id} {d.confidence:.2f}"
                cv2.putText(image, label, (x1, y2 + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, OTHER, 2)
    draw_falls(image, CameraState("demo", "", "live", 0.0, 0.0, falls=tuple(falls)))
    return falls


def image_paths(source: str) -> list[Path] | None:
    """Image file or folder of images -> paths; anything else -> None (video / webcam)."""
    path = Path(source)
    if path.is_dir():
        return sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
    if path.suffix.lower() in IMAGE_EXTENSIONS:
        return [path]
    return None


def run_images(paths: list[Path], model: YoloFallModel, args: argparse.Namespace) -> None:
    out_dir: Path | None = args.record
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
    for path in paths:
        image = cv2.imread(str(path))
        if image is None:
            print(f"  {path.name}: unreadable")
            continue
        falls = draw(image, model.detect(image), model.config, args.all_classes)
        best = max((f.confidence for f in falls), default=None)
        print(f"  {path.name}: {len(falls)} fall box(es)" + (f", max {best:.2f}" if falls else ""))
        if out_dir is not None:
            cv2.imwrite(str(out_dir / path.name), image)
        if not args.no_window:
            cv2.imshow("HeatGuard - fall model", image)
            if cv2.waitKey(0) & 0xFF in (ord("q"), 27):
                break
    cv2.destroyAllWindows()


def run_stream(model: YoloFallModel, args: argparse.Namespace) -> None:
    source = open_source(camera_config(args), SystemClock())
    pacer = RatePacer(args.rate)
    output = DemoOutput("HeatGuard - fall model", args)
    frames = with_fall = 0
    first: float | None = None
    started = time.monotonic()
    try:
        while not source.ended:
            frame = source.next_frame()
            if frame is None or not pacer.accept(frame.t):
                continue
            image = frame.image.copy()
            falls = draw(image, model.detect(frame.image), model.config, args.all_classes)
            frames += 1
            if falls:
                with_fall += 1
                first = frame.t if first is None else first
            if not output.show(image):
                break
    except KeyboardInterrupt:
        pass
    finally:
        source.release()
        output.close()
    elapsed = time.monotonic() - started
    print(f"analyzed {frames} frames in {elapsed:.1f}s; {with_fall} with a fall box")
    if first is not None:
        print(f"  first fall box at t = {first:.1f}s")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fall-model demo (raw detections, no alerts).")
    add_source_args(parser)
    parser.add_argument("--model", default=FallConfig().model, help="weights in the models dir")
    parser.add_argument("--conf", type=float, default=FallConfig().confidence)
    parser.add_argument("--all-classes", action="store_true", help="also draw non-fall boxes")
    args = parser.parse_args()

    config = replace(FallConfig(), model=args.model, confidence=args.conf)
    path = resolve_model(config.model, runtime_paths().models_dir)
    try:
        model = YoloFallModel(path, config)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 2
    images = image_paths(args.source)
    if images is not None:
        if not images:
            print(f"no images in {args.source}", file=sys.stderr)
            return 2
        run_images(images, model, args)
    else:
        run_stream(model, args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
