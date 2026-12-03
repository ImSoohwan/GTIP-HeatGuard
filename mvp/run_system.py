"""The whole system: all cameras, 4 layers, fusion, one composited video.

    uv run python mvp/run_system.py                                  # config/heatguard.toml
    uv run python mvp/run_system.py --source 0 --source 1            # two webcams
    uv run python mvp/run_system.py --source clip.mp4 --every-frame --dummy-sensors \\
        --no-window --record system.mp4 --csv work_time.csv
    uv run python mvp/run_system.py --show skin_temp --hide skeleton --lang ko
    uv run python mvp/run_system.py --fall                           # + raw fall-model boxes

Without a config file the built-in defaults are used (webcam 0 unless --source is given).
Keys: 1-0 toggle overlays, u HUD, p panel, l language, h help, q / Esc quit.
"""

import argparse
import sys
import time
from dataclasses import replace
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import parse_source, runtime_paths  # noqa: E402

from heatguard_core import ConfigError, WorkloadLevel  # noqa: E402
from heatguard_pipeline import (  # noqa: E402
    SystemConfig,
    build_system,
    check_models,
    load_system_config,
    write_sessions_csv,
)
from heatguard_vision.camera import CameraConfig  # noqa: E402
from heatguard_viz import HOTKEYS, Compositor, VideoSink  # noqa: E402

TITLE = "HeatGuard"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="HeatGuard full system demo.")
    p.add_argument("--config", type=Path, help="TOML file (default: HEATGUARD_CONFIG)")
    p.add_argument(
        "--source",
        action="append",
        help="camera source (repeatable): webcam index, video file or rtsp:// URL; "
        "replaces the cameras of the config",
    )
    p.add_argument("--every-frame", action="store_true", help="video files at video time")
    p.add_argument("--rate", type=float, help="analysis rate in Hz")
    p.add_argument(
        "--dummy-sensors",
        action="store_true",
        help="dummy skin temp + WBGT (demo); a lone worker's skin temp is compared with a fixed "
        "baseline so one person is enough",
    )
    p.add_argument("--fall", action="store_true", help="run the fall model and show its boxes")
    p.add_argument("--show", default="", help="comma-separated overlays to turn on ('all' ok)")
    p.add_argument("--hide", default="", help="comma-separated overlays to turn off")
    p.add_argument("--lang", choices=["en", "ko", "vi"])
    p.add_argument("--record", type=Path, help="save the composited video")
    p.add_argument("--csv", type=Path, help="write per-session work times when the run ends")
    p.add_argument("--no-window", action="store_true", help="no preview window")
    return p.parse_args()


def load_config(args: argparse.Namespace) -> SystemConfig:
    paths = runtime_paths()
    path = args.config or paths.config_path
    if path.is_file():
        config = load_system_config(path)
        print(f"config: {path}")
    elif args.config:
        raise ConfigError(f"{path}: file not found")
    else:
        config = SystemConfig(cameras=(CameraConfig("cam-0", 0),))
        print(f"config: built-in defaults ({path} not found)")
    if args.source:
        cams = tuple(
            CameraConfig(f"cam-{i}", parse_source(s), name=Path(s).name if not s.isdigit() else "")
            for i, s in enumerate(args.source)
        )
        config = replace(config, cameras=cams)
    analysis = config.analysis
    if args.every_frame:
        analysis = replace(analysis, every_frame=True)
    if args.rate:
        analysis = replace(analysis, rate_hz=args.rate)
    overlay = config.overlay
    if args.fall:
        analysis = replace(analysis, fall_detection=True)
        overlay = replace(overlay, fall=True)
    overlay = overlay.with_overlays(args.show.split(","), args.hide.split(","))
    if args.lang:
        overlay = replace(overlay, lang=args.lang)
    config = replace(config, analysis=analysis, overlay=overlay)
    if args.dummy_sensors:
        config = replace(
            config,
            skin_temp=replace(
                config.skin_temp,
                source="dummy",
                dummy_solo_baseline_c=(
                    config.skin_temp.dummy_solo_baseline_c
                    if config.skin_temp.dummy_solo_baseline_c is not None
                    else config.skin_temp.dummy.base_c
                ),
            ),
            wbgt=replace(config.wbgt, source="dummy"),
        )
    record = args.record or _output(config.output.record, paths.output_dir)
    csv_path = args.csv or _output(config.output.csv, paths.output_dir)
    return replace(config, output=replace(config.output, record=record, csv=csv_path))


def _output(path: Path | None, output_dir: Path) -> Path | None:
    if path is None:
        return None
    return path if path.is_absolute() else output_dir / path


def main() -> int:
    args = parse_args()
    try:
        config = load_config(args)
    except (ConfigError, ValueError) as e:
        print(f"config error: {e}", file=sys.stderr)
        return 2
    paths = runtime_paths()
    missing = check_models(config, paths)
    if missing:
        print("\n".join(missing), file=sys.stderr)
        return 2

    system = build_system(config, paths)
    compositor = Compositor(config.overlay)
    sink = (
        VideoSink(config.output.record, config.analysis.rate_hz) if config.output.record else None
    )
    window = not args.no_window
    if window:
        cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
    show_help = False
    rendered = 0
    started = time.monotonic()
    print(f"cameras: {[c.camera_id for c in config.cameras]}  overlays: {config.overlay.enabled()}")

    system.start()
    last_render = 0.0
    try:
        while system.running:
            updated = system.wait_for_update(0.2)
            # Without new results (camera lost, still connecting) refresh once a second, so the
            # HUD can show "No video" instead of a frozen last frame.
            if not updated and time.monotonic() - last_render < 1.0:
                if window and cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
                continue
            last_render = time.monotonic()
            scene, frames = system.snapshot()
            image = compositor.render(frames, scene, show_help)
            rendered += 1
            if sink is not None and updated:
                sink.write(image, system.now())
            if window:
                cv2.imshow(TITLE, image)
                key = chr(cv2.waitKey(1) & 0xFF)
                if key in ("q", "\x1b"):
                    break
                if key in HOTKEYS:
                    compositor.options = compositor.options.toggled(HOTKEYS[key])
                elif key == "l":
                    compositor.options = compositor.options.next_language()
                elif key == "h":
                    show_help = not show_help
    except KeyboardInterrupt:
        pass
    finally:
        system.stop()
        if sink is not None and sink.close():
            print(f"video: {config.output.record}")
        if window:
            cv2.destroyAllWindows()

    _summary(system, config, rendered, time.monotonic() - started)
    return 0


def _summary(system, config: SystemConfig, rendered: int, elapsed: float) -> None:  # noqa: ANN001
    print(f"rendered {rendered} frames in {elapsed:.1f}s")
    for s in system.status():
        state = f"error: {s.error}" if s.error else ("done" if s.finished else "stopped")
        print(f"  {s.camera_id} ({s.name}): {state}")
    sessions = system.shared.work_time.ledger.sessions()
    for session in sessions:
        per_level = "  ".join(f"{lv.value} {session.seconds[lv]:.0f}s" for lv in WorkloadLevel)
        print(f"  {session.session_id}: {session.total_seconds:.0f}s ({per_level})")
    scene, _ = system.snapshot()
    for w in scene.workers:
        risk = "N/A" if w.risk.score is None else f"{w.risk.score:.0f}"
        missing = [m.value for m in w.risk.missing_layers]
        note = f" missing {missing}" if missing else ""
        print(f"  {w.worker_id}: risk {risk} ({w.risk.status}){note}")
    if config.output.csv is not None:
        tags = {w.worker_id: w.tag_id for w in scene.workers}
        write_sessions_csv(config.output.csv, sessions, tags)
        print(f"csv: {config.output.csv}")


if __name__ == "__main__":
    raise SystemExit(main())
