"""Standalone work-intensity demo: person tracking + pose -> light / moderate / heavy per person.

    uv run python mvp/run_workload.py                       # webcam 0
    uv run python mvp/run_workload.py --tune                # live threshold / body-weight sliders
    uv run python mvp/run_workload.py --source clip.mp4 --every-frame --no-window --record out.mp4

No worker identification here (see run_work_time.py). Keys: q / Esc quit.

``--tune`` shows sliders for both level thresholds and the body-motion weight, plus a 10 s
average of every person's intensity: have a worker do light / moderate / heavy work and set the
thresholds between the averages. Put the values into config/heatguard.toml afterwards.
"""

import argparse
import sys
import time
from collections import deque
from dataclasses import replace
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import DemoOutput, RatePacer, add_source_args, camera_config, runtime_paths  # noqa: E402
from _draw import LEVEL_COLORS, draw_lines, draw_person, level_text  # noqa: E402

from heatguard_core import SystemClock  # noqa: E402
from heatguard_risk.layers.workload import (  # noqa: E402
    LevelThresholds,
    MotionConfig,
    PersonPose,
    TrackWorkload,
    TrackWorkloadEstimator,
    WorkloadConfig,
)
from heatguard_vision.camera import open_source  # noqa: E402
from heatguard_vision.models import resolve_model  # noqa: E402
from heatguard_vision.person import PersonTrackerConfig, YoloPersonTracker  # noqa: E402
from heatguard_vision.pose import MediaPipePoseEstimator, PoseConfig  # noqa: E402

TITLE = "HeatGuard - work intensity"
AVERAGE_S = 10.0


class Tuner:
    """cv2 trackbars on the preview window -> workload config."""

    def __init__(self, config: WorkloadConfig) -> None:
        th = config.thresholds
        cv2.createTrackbar(
            "light/moderate x1000", TITLE, round(th.light_moderate * 1000), 500, _noop
        )
        cv2.createTrackbar(
            "moderate/heavy x1000", TITLE, round(th.moderate_heavy * 1000), 800, _noop
        )
        cv2.createTrackbar(
            "body weight x100", TITLE, round(config.motion.body_weight * 100), 100, _noop
        )

    def read(self, config: WorkloadConfig) -> WorkloadConfig:
        low = cv2.getTrackbarPos("light/moderate x1000", TITLE) / 1000
        high = max(low + 0.001, cv2.getTrackbarPos("moderate/heavy x1000", TITLE) / 1000)
        weight = cv2.getTrackbarPos("body weight x100", TITLE) / 100
        return replace(
            config,
            thresholds=LevelThresholds(low, high),
            motion=config.motion.with_body_weight(weight),
        )


def _noop(_: int) -> None:
    pass


def main() -> int:
    parser = argparse.ArgumentParser(description="Work-intensity demo.")
    add_source_args(parser)
    defaults = WorkloadConfig()
    parser.add_argument("--tune", action="store_true", help="show tuning sliders (needs a window)")
    parser.add_argument("--th-low-mid", type=float, default=defaults.thresholds.light_moderate)
    parser.add_argument("--th-mid-high", type=float, default=defaults.thresholds.moderate_heavy)
    parser.add_argument("--body-weight", type=float, default=defaults.motion.body_weight)
    args = parser.parse_args()
    if args.tune and args.no_window:
        parser.error("--tune needs the preview window")

    config = WorkloadConfig(
        motion=MotionConfig(body_weight=args.body_weight),
        thresholds=LevelThresholds(args.th_low_mid, args.th_mid_high),
    )
    paths = runtime_paths()
    tracker = YoloPersonTracker(
        resolve_model(PersonTrackerConfig().model, paths.models_dir), PersonTrackerConfig()
    )
    pose = MediaPipePoseEstimator(resolve_model(PoseConfig().model, paths.models_dir))
    estimator = TrackWorkloadEstimator(args.camera_id, config)
    source = open_source(camera_config(args), SystemClock())
    pacer = RatePacer(args.rate)
    output = DemoOutput(TITLE, args)
    tuner = Tuner(config) if args.tune else None
    recent: dict[int, deque[tuple[float, float]]] = {}
    level_frames: dict[str, int] = {}
    frames = 0
    started = time.monotonic()
    try:
        while not source.ended:
            frame = source.next_frame()
            if frame is None or not pacer.accept(frame.t):
                continue
            if tuner is not None:
                estimator.config = tuner.read(estimator.config)
            persons = tracker.track(frame.image)
            poses = [
                PersonPose(p.track_id, p.box, pose.estimate(frame.image, p.box)) for p in persons
            ]
            results = estimator.update(frame.t, poses)
            frames += 1
            image = frame.image.copy()
            lines = [f"{args.camera_id}  {pacer.effective_hz:.1f}/{args.rate:g} Hz"]
            if tuner is not None:
                th = estimator.config.thresholds
                lines.append(
                    f"thresholds {th.light_moderate:.3f} / {th.moderate_heavy:.3f}"
                    f"  body weight {estimator.config.motion.body_weight:.2f}"
                )
            for r in results:
                level_frames[level_text(r.level)] = level_frames.get(level_text(r.level), 0) + 1
                avg = _average(recent, r, AVERAGE_S)
                label = f"#{r.track.track_id} {level_text(r.level)}"
                if r.intensity is not None:
                    label += f" {r.intensity:.3f}"
                draw_person(image, r.box, label, LEVEL_COLORS[r.level], r.keypoints)
                if tuner is not None:
                    lines.append(f"#{r.track.track_id}: 10 s average {_fmt(avg)}")
            _forget(recent, {r.track.track_id for r in results})
            draw_lines(image, lines)
            if not output.show(image):
                break
    except KeyboardInterrupt:
        pass
    finally:
        source.release()
        pose.close()
        output.close()

    print(f"analyzed {frames} frames in {time.monotonic() - started:.1f}s")
    print("person-frames per level:", dict(sorted(level_frames.items())))
    return 0


def _average(
    recent: dict[int, deque[tuple[float, float]]], r: TrackWorkload, window_s: float
) -> float | None:
    q = recent.setdefault(r.track.track_id, deque())
    if r.intensity is not None:
        q.append((r.t, r.intensity))
    while q and r.t - q[0][0] > window_s:
        q.popleft()
    return sum(v for _, v in q) / len(q) if q else None


def _forget(recent: dict[int, deque[tuple[float, float]]], alive: set[int]) -> None:
    for track_id in [k for k in recent if k not in alive]:
        del recent[track_id]


def _fmt(value: float | None) -> str:
    return "-" if value is None else f"{value:.3f}"


if __name__ == "__main__":
    raise SystemExit(main())
