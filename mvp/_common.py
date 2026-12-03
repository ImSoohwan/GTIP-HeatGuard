"""Helpers shared by the MVP demo scripts (argument parsing, paths, frame pacing)."""

import argparse
from pathlib import Path

import cv2
import numpy as np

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


class DemoOutput:
    """Preview window and optional recording of annotated frames."""

    def __init__(self, title: str, args: argparse.Namespace) -> None:
        self.title = title
        self.window = not args.no_window
        self.record: Path | None = args.record
        self.rate: float = args.rate
        self._writer: cv2.VideoWriter | None = None
        if self.window:
            cv2.namedWindow(title, cv2.WINDOW_NORMAL)

    def show(self, image: np.ndarray) -> bool:
        """Write/show one frame; False when the user pressed q or Esc."""
        if self.record is not None:
            if self._writer is None:
                self.record.parent.mkdir(parents=True, exist_ok=True)
                h, w = image.shape[:2]
                fourcc = cv2.VideoWriter.fourcc(*"mp4v")
                self._writer = cv2.VideoWriter(str(self.record), fourcc, self.rate, (w, h))
            self._writer.write(image)
        if self.window:
            cv2.imshow(self.title, image)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                return False
        return True

    def close(self) -> None:
        if self._writer is not None:
            self._writer.release()
        cv2.destroyAllWindows()
