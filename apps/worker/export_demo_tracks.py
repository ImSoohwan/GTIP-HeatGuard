"""Export archived-model observations for the two demo environments."""

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2

from wbgt_pilot.workload import WorkloadObservation
from wbgt_worker.work_intensity import ANALYSIS_RATE, MODEL_VERSION, WorkIntensityModel

SCENES = (
    (
        "indoor-work",
        "indoor",
        "Indoor work",
        "single",
        (("indoor-work", "Hallway · fixed camera"),),
    ),
    (
        "linked-views",
        "indoor",
        "Two-angle replay",
        "linked",
        (("indoor-front", "Front camera"), ("indoor-overhead", "Ceiling camera")),
    ),
    (
        "outdoor-work",
        "outdoor",
        "Outdoor work",
        "independent",
        (("outdoor-wide", "Wide · fixed camera"), ("outdoor-close", "Close · site footage")),
    ),
)

# Hand-checked normalized keyframes for the single UR Fall participant.
REFERENCE_BOXES = {
    "indoor-front": (
        (3.5, (0.20, 0.69, 0.58, 1.0)),
        (4.0, (0.30, 0.75, 0.67, 1.0)),
        (4.5, (0.35, 0.76, 0.67, 1.0)),
        (5.33, (0.35, 0.76, 0.66, 1.0)),
    ),
    "indoor-overhead": (
        (3.0, (0.35, 0.00, 0.62, 0.43)),
        (3.5, (0.28, 0.10, 0.56, 0.77)),
    ),
}


def reference_box(key: str, timestamp: float) -> list[float] | None:
    points = REFERENCE_BOXES.get(key, ())
    for (start, first), (end, second) in zip(points, points[1:]):
        if start <= timestamp <= end:
            fraction = (timestamp - start) / (end - start)
            return [round(a + (b - a) * fraction, 4) for a, b in zip(first, second, strict=True)]
    return None


def export_view(
    asset_dir: Path,
    model_dir: Path,
    key: str,
    name: str,
    identity_mode: str,
) -> dict:
    cv2.setNumThreads(1)
    video = cv2.VideoCapture(str(asset_dir / f"{key}.mp4"))
    if not video.isOpened():
        raise ValueError(f"cannot open demo video {key}")
    model = WorkIntensityModel(model_dir / "yolo11n.pt", model_dir / "pose_landmarker_lite.task")
    width = int(video.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(video.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = video.get(cv2.CAP_PROP_FPS)
    frames = []
    index = 0
    last = -1.0
    try:
        while True:
            ok, frame = video.read()
            if not ok:
                break
            timestamp = index / fps
            index += 1
            if timestamp - last < 0.95 / ANALYSIS_RATE:
                continue
            last = timestamp
            observations = model.observe(frame, timestamp)
            # UR Fall's two views show one annotated participant in the same take.
            if identity_mode == "linked":
                observations = sorted(
                    observations,
                    key=lambda item: (item.box[2] - item.box[0]) * (item.box[3] - item.box[1]),
                    reverse=True,
                )[:1]
            tracks = []
            for track in observations:
                score = track.score
                # Distant pose crops in replay can amplify a few pixels of jitter.
                box_width = track.box[2] - track.box[0]
                box_height = track.box[3] - track.box[1]
                if box_width < 16 or box_height < max(36, height * 0.075):
                    score = None
                if score is not None and not math.isfinite(score):
                    score = None
                left, top, right, bottom = (
                    min(max(x / axis, 0), 1)
                    for x, axis in zip(track.box, (width, height, width, height), strict=True)
                )
                if left >= right or top >= bottom:
                    continue
                label = WorkloadObservation.level_for_score(score) if score is not None else None
                tracks.append(
                    {
                        "id": "Worker 01"
                        if identity_mode == "linked"
                        else f"{name} / {track.track_id:02d}",
                        "box": [round(x, 4) for x in (left, top, right, bottom)],
                        "level": label,
                        "score": round(score, 4) if score is not None else None,
                        "reference_box": False,
                    }
                )
            if not tracks and (box := reference_box(key, timestamp)) is not None:
                tracks.append(
                    {
                        "id": "Worker 01",
                        "box": box,
                        "level": None,
                        "score": None,
                        "reference_box": True,
                    }
                )
            frames.append({"time": round(timestamp, 4), "tracks": tracks})
    finally:
        video.release()
        model.close()
    if not frames or not any(frame["tracks"] for frame in frames):
        raise ValueError(f"no person tracks found in {key}")
    return {
        "id": key,
        "label": name,
        "width": width,
        "height": height,
        "duration": index / fps,
        "frames": frames,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    args = parser.parse_args()

    scenes = []
    with ProcessPoolExecutor(max_workers=2) as executor:
        for key, environment, label, identity_mode, views in SCENES:
            futures = [
                executor.submit(export_view, args.assets, args.models, view, name, identity_mode)
                for view, name in views
            ]
            cameras = [future.result() for future in futures]
            print(f"{key}: {sum(len(camera['frames']) for camera in cameras)} frames", flush=True)
            scenes.append(
                {
                    "id": key,
                    "environment": environment,
                    "label": label,
                    "identity": identity_mode,
                    "cameras": cameras,
                }
            )
    data = {"model_version": MODEL_VERSION, "scenes": scenes}
    (args.assets / "tracks.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
