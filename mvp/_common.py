"""Helpers shared by the MVP demo scripts (arguments, paths, frame pacing, config read/save)."""

import argparse
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path

import cv2
import numpy as np

from heatguard_core import ConfigError, RuntimePaths, from_mapping, load_toml, update_toml_file
from heatguard_pipeline import load_system_config
from heatguard_vision.camera import CameraConfig
from heatguard_vision.camera import RatePacer as RatePacer  # re-exported for the demos

EXAMPLE_CONFIG = Path(__file__).resolve().parents[1] / "config" / "heatguard.example.toml"

type Updates = Mapping[str, Mapping[str, float]]
"""``{"fall": {"confidence": 0.6}}``: dotted TOML table -> key -> value."""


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


def load_section[T](cls: type[T], path: Path, section: str, explicit: bool) -> T:
    """One section of the config file as ``cls`` (defaults if the file is missing).

    ``explicit``: the path was given on the command line, so a missing file is an error.
    """
    if path.is_file():
        print(f"config: {path}")
        node = load_toml(path)
        for part in section.split("."):
            node = node.get(part) or {}
        return from_mapping(cls, node, section)
    if explicit:
        raise ConfigError(f"{path}: file not found")
    print(f"config: built-in defaults ({path} not found)")
    return cls()


def toml_snippet(updates: Updates) -> str:
    lines = []
    for table, values in updates.items():
        lines.append(f"[{table}]")
        lines.extend(f"{key} = {value}" for key, value in values.items())
    return "\n".join(lines)


def save_config_values(path: Path, updates: Updates) -> int:
    """Write ``updates`` into the config file, keeping everything else (exit code).

    A missing file is created from config/heatguard.example.toml. If the result no longer loads
    as a system config, the previous file is restored.
    """
    before = path.read_text(encoding="utf-8") if path.is_file() else None
    try:
        if before is None and EXAMPLE_CONFIG.is_file():
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(EXAMPLE_CONFIG, path)
        update_toml_file(path, updates)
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
