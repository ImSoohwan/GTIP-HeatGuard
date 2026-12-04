"""Standalone fall-model demo: raw per-frame "fall" boxes on a webcam, video, image or folder.

    uv run python mvp/run_fall.py                                    # webcam 0
    uv run python mvp/run_fall.py --tune                             # live confidence slider
    uv run python mvp/run_fall.py --tune --save                      # ... written to the config
    uv run python mvp/run_fall.py --source clip.mp4 --every-frame --no-window --record out.mp4
    uv run python mvp/run_fall.py --source samples/ --record out/    # images: annotated copies
    uv run python mvp/run_fall.py --conf 0.5 --all-classes

Keys: q / Esc quit (images: any other key for the next one).

Starts from the ``[fall]`` values of the config file (``--config``, default HEATGUARD_CONFIG,
i.e. config/heatguard.toml); ``--model`` / ``--conf`` override them. ``--tune`` adds a confidence
slider to the window (images are redrawn as it moves). On exit the final confidence is printed as
TOML; with ``--save`` it is written into the config file (only ``[fall] confidence`` changes;
comments are kept; a missing file is created from config/heatguard.example.toml).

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

from _common import (  # noqa: E402
    DemoOutput,
    RatePacer,
    add_source_args,
    camera_config,
    load_section,
    runtime_paths,
    save_config_values,
    toml_snippet,
)
from _draw import draw_lines  # noqa: E402

from heatguard_core import CameraState, ConfigError, Detection, SystemClock  # noqa: E402
from heatguard_vision.camera import open_source  # noqa: E402
from heatguard_vision.fall import FallConfig, YoloFallModel, fall_detections  # noqa: E402
from heatguard_vision.models import resolve_model  # noqa: E402
from heatguard_viz.overlays.camera import draw_falls  # noqa: E402

TITLE = "HeatGuard - fall model"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}
OTHER = (60, 200, 60)
SLIDER = "confidence x100"
MIN_CONFIDENCE = 0.01
"""Lowest slider value used (0 would let YOLO return every candidate box)."""


class Tuner:
    """cv2 trackbar on the preview window -> fall confidence threshold."""

    def __init__(self, confidence: float) -> None:
        cv2.createTrackbar(SLIDER, TITLE, round(confidence * 100), 100, _noop)

    def read(self) -> float:
        return max(MIN_CONFIDENCE, cv2.getTrackbarPos(SLIDER, TITLE) / 100)


def _noop(_: int) -> None:
    pass


def draw(
    image: np.ndarray, detections: list[Detection], config: FallConfig, all_classes: bool
) -> list[Detection]:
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
    window = not args.no_window
    if window:
        cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
    tuner = Tuner(model.config.confidence) if args.tune else None
    for path in paths:
        image = cv2.imread(str(path))
        if image is None:
            print(f"  {path.name}: unreadable")
            continue
        key = -1
        annotated = image.copy()
        falls: list[Detection] = []
        if tuner is None:
            falls = draw(annotated, model.detect(image), model.config, args.all_classes)
            if window:
                cv2.imshow(TITLE, annotated)
                key = cv2.waitKey(0) & 0xFF
        else:
            # Detect once at the lowest threshold, then filter: moving the slider needs no new
            # inference. Same boxes as running YOLO at that threshold, because NMS only ever
            # removes the lower-scoring box of an overlapping pair.
            candidates = _detect_at(model, image, MIN_CONFIDENCE)
            shown = -1.0
            while True:
                if cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1:
                    key = 27  # window closed
                    break
                confidence = tuner.read()
                if confidence != shown:
                    shown = confidence
                    model.config = replace(model.config, confidence=confidence)
                    annotated = image.copy()
                    kept = [d for d in candidates if d.confidence >= confidence]
                    falls = draw(annotated, kept, model.config, args.all_classes)
                    draw_lines(annotated, [f"confidence {confidence:.2f}"])
                    cv2.imshow(TITLE, annotated)
                key = cv2.waitKey(50) & 0xFF
                if key != 0xFF:
                    break
        best = max((f.confidence for f in falls), default=None)
        print(f"  {path.name}: {len(falls)} fall box(es)" + (f", max {best:.2f}" if falls else ""))
        if out_dir is not None:
            cv2.imwrite(str(out_dir / path.name), annotated)
        if key in (ord("q"), 27):
            break
    cv2.destroyAllWindows()


def _detect_at(model: YoloFallModel, image: np.ndarray, confidence: float) -> list[Detection]:
    """``model.detect`` at another threshold, leaving ``model.config`` as it was."""
    saved = model.config
    model.config = replace(saved, confidence=confidence)
    try:
        return model.detect(image)
    finally:
        model.config = saved


def run_stream(model: YoloFallModel, args: argparse.Namespace) -> None:
    source = open_source(camera_config(args), SystemClock())
    pacer = RatePacer(args.rate)
    output = DemoOutput(TITLE, args)
    tuner = Tuner(model.config.confidence) if args.tune else None
    frames = with_fall = 0
    first: float | None = None
    started = time.monotonic()
    try:
        while not source.ended:
            frame = source.next_frame()
            if frame is None or not pacer.accept(frame.t):
                continue
            if tuner is not None:
                model.config = replace(model.config, confidence=tuner.read())
            image = frame.image.copy()
            falls = draw(image, model.detect(frame.image), model.config, args.all_classes)
            if tuner is not None:
                draw_lines(image, [f"confidence {model.config.confidence:.2f}"])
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
    parser.add_argument("--config", type=Path, help="TOML file (default: HEATGUARD_CONFIG)")
    parser.add_argument("--model", help="weights in the models dir (default: [fall] model)")
    parser.add_argument("--conf", type=float, help="confidence threshold (default: [fall])")
    parser.add_argument("--all-classes", action="store_true", help="also draw non-fall boxes")
    parser.add_argument("--tune", action="store_true", help="show a confidence slider")
    parser.add_argument("--save", action="store_true", help="write the confidence to --config")
    args = parser.parse_args()
    if args.tune and args.no_window:
        parser.error("--tune needs the preview window")

    paths = runtime_paths()
    config_path: Path = args.config or paths.config_path
    try:
        config = load_section(FallConfig, config_path, "fall", explicit=args.config is not None)
        if args.model is not None:
            config = replace(config, model=args.model)
        if args.conf is not None:
            config = replace(config, confidence=args.conf)
    except (ConfigError, ValueError) as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    try:
        model = YoloFallModel(resolve_model(config.model, paths.models_dir), config)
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

    updates = {"fall": {"confidence": round(model.config.confidence, 2)}}
    print("\nfall values (TOML):\n" + toml_snippet(updates))
    if args.save:
        return save_config_values(config_path, updates)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
