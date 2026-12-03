"""Helpers shared by the MVP demo scripts (argument parsing, paths, frame pacing)."""

import argparse
from pathlib import Path

from heatguard_core import RuntimePaths
from heatguard_vision.camera import CameraConfig


def parse_source(value: str) -> int | str:
    """``"0"`` -> webcam 0; anything else is a file path or stream URL."""
    return int(value) if value.isdigit() else value


def add_source_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--source", default="0", help="webcam index, video file or rtsp:// URL (default: 0)"
    )
    parser.add_argument("--camera-id", default="cam-0", help="camera identifier (default: cam-0)")
    parser.add_argument(
        "--every-frame",
        action="store_true",
        help="video files: analyze every frame at video time (reproducible) instead of real time",
    )
    parser.add_argument("--rate", type=float, default=6.0, help="analysis rate in Hz (default: 6)")
    parser.add_argument("--record", type=Path, help="save the annotated video to this file")
    parser.add_argument("--no-window", action="store_true", help="do not open a preview window")


def camera_config(args: argparse.Namespace) -> CameraConfig:
    return CameraConfig(
        camera_id=args.camera_id, source=parse_source(args.source), realtime=not args.every_frame
    )


def runtime_paths() -> RuntimePaths:
    return RuntimePaths.from_env()


class RatePacer:
    """Lets through at most ``rate_hz`` frames per second of frame time (legacy behavior)."""

    def __init__(self, rate_hz: float) -> None:
        self._period = 1.0 / rate_hz
        self._last: float | None = None
        self._intervals: list[float] = []

    def accept(self, t: float) -> bool:
        if self._last is not None and t - self._last < self._period * 0.95:
            return False
        if self._last is not None:
            self._intervals = (self._intervals + [t - self._last])[-18:]
        self._last = t
        return True

    @property
    def effective_hz(self) -> float:
        if not self._intervals:
            return 0.0
        return len(self._intervals) / sum(self._intervals)
