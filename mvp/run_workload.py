"""Standalone work-intensity demo: person tracking + pose -> light / moderate / heavy per person.

    uv run python mvp/run_workload.py                       # webcam 0
    uv run python mvp/run_workload.py --tune                # live threshold / body-weight sliders
    uv run python mvp/run_workload.py --tune --save         # ... and write them to the config file
    uv run python mvp/run_workload.py --source clip.mp4 --every-frame --no-window --record out.mp4

No worker identification here (see run_work_time.py). Keys: q / Esc quit.

Starts from the ``[workload]`` values of the config file (``--config``, default HEATGUARD_CONFIG,
i.e. config/heatguard.toml); ``--th-low-mid`` / ``--th-mid-high`` / ``--body-weight`` override
them. ``--tune`` shows sliders for both level thresholds and the body-motion weight, plus a 10 s
average of every person's intensity: have a worker do light / moderate / heavy work and set the
thresholds between the averages. On exit the final values are printed as TOML; with ``--save``
they are written into the config file (only those three keys change; comments are kept; a
missing file is created from config/heatguard.example.toml).
"""

import argparse
import shutil
import sys
import time
from collections import deque
from dataclasses import replace
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import DemoOutput, RatePacer, add_source_args, camera_config, runtime_paths  # noqa: E402
from _draw import LEVEL_COLORS, draw_lines, draw_person, level_text  # noqa: E402

from heatguard_core import (  # noqa: E402
    ConfigError,
    SystemClock,
    from_mapping,
    load_toml,
    update_toml_file,  # noqa: E402
)
from heatguard_pipeline import load_system_config  # noqa: E402
from heatguard_risk.layers.workload import (  # noqa: E402
    LevelThresholds,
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
EXAMPLE_CONFIG = Path(__file__).resolve().parents[1] / "config" / "heatguard.example.toml"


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
    parser.add_argument("--config", type=Path, help="TOML file (default: HEATGUARD_CONFIG)")
    parser.add_argument("--tune", action="store_true", help="show tuning sliders (needs a window)")
    parser.add_argument("--save", action="store_true", help="write the final values to --config")
    parser.add_argument("--th-low-mid", type=float, help="light/moderate threshold")
    parser.add_argument("--th-mid-high", type=float, help="moderate/heavy threshold")
    parser.add_argument("--body-weight", type=float, help="whole-body motion weight (0-1)")
    args = parser.parse_args()
    if args.tune and args.no_window:
        parser.error("--tune needs the preview window")

    paths = runtime_paths()
    config_path: Path = args.config or paths.config_path
    try:
        config = _start_config(config_path, args)
    except (ConfigError, ValueError) as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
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
    final = estimator.config
    print("\nworkload values (TOML):\n" + _toml_snippet(final))
    if args.save:
        return _save(config_path, final)
    return 0


def _start_config(path: Path, args: argparse.Namespace) -> WorkloadConfig:
    """``[workload]`` of the config file (if it exists), then the command-line overrides."""
    if path.is_file():
        config = from_mapping(WorkloadConfig, load_toml(path).get("workload"), "workload")
        print(f"config: {path}")
    elif args.config:
        raise ConfigError(f"{path}: file not found")
    else:
        config = WorkloadConfig()
        print(f"config: built-in defaults ({path} not found)")
    th = config.thresholds
    thresholds = LevelThresholds(
        th.light_moderate if args.th_low_mid is None else args.th_low_mid,
        th.moderate_heavy if args.th_mid_high is None else args.th_mid_high,
    )
    motion = config.motion
    if args.body_weight is not None:
        motion = motion.with_body_weight(args.body_weight)
    return replace(config, thresholds=thresholds, motion=motion)


def _updates(config: WorkloadConfig) -> dict[str, dict[str, float]]:
    th = config.thresholds
    return {
        "workload.thresholds": {
            "light_moderate": round(th.light_moderate, 3),
            "moderate_heavy": round(th.moderate_heavy, 3),
        },
        "workload.motion": {"body_weight": round(config.motion.body_weight, 2)},
    }


def _toml_snippet(config: WorkloadConfig) -> str:
    out = []
    for table, values in _updates(config).items():
        out.append(f"[{table}]")
        out.extend(f"{key} = {value}" for key, value in values.items())
    return "\n".join(out)


def _save(path: Path, config: WorkloadConfig) -> int:
    """Write the three values into ``path``; the file must still load as a system config."""
    before = path.read_text(encoding="utf-8") if path.is_file() else None
    try:
        if before is None and EXAMPLE_CONFIG.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(EXAMPLE_CONFIG, path)
        update_toml_file(path, _updates(config))
        load_system_config(path)
    except (ConfigError, ValueError, OSError) as e:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(before, encoding="utf-8")
        print(f"not saved ({path} unchanged): {e}", file=sys.stderr)
        return 1
    print(f"saved to {path}")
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
