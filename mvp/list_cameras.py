"""List the webcams connected to this machine, with a snapshot of each.

    uv run python mvp/list_cameras.py                  # table + one window with every camera
    uv run python mvp/list_cameras.py --no-window      # table only
    uv run python mvp/list_cameras.py --max-index 4 --width 1280 --height 720

Prints each working index (the value for ``--source``), the frame size the camera delivers when
asked for ``--width`` x ``--height`` (default 1920x1080 = the config default), and the device
name if available. Then it prints the matching ``run_system.py`` command and ``[[cameras]]``
blocks for config/heatguard.toml. The window labels each snapshot with its index so you can tell
the cameras apart. Any key closes it.

A camera that another program is using (e.g. a running run_system.py) is not listed. Device
names need the optional ``pygrabber`` package on Windows; without it only indices are shown.
"""

import argparse
import os
import sys
from pathlib import Path

# Probing missing indices makes OpenCV print a warning per index; keep real errors only.
os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")

import cv2  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _draw import draw_lines  # noqa: E402

from heatguard_vision.camera import CameraInfo, list_cameras  # noqa: E402
from heatguard_viz.mosaic import fit, mosaic  # noqa: E402

TITLE = "HeatGuard - cameras"
CELL = (640, 360)
BLANK_STD = 2.0
"""Per-channel pixel standard deviation below which a frame counts as blank (one flat color)."""
BLANK_NOTE = "blank frame (virtual / inactive camera?)"


def main() -> int:
    parser = argparse.ArgumentParser(description="List connected webcams.")
    parser.add_argument("--max-index", type=int, default=10, help="probe 0..N-1 (default: 10)")
    parser.add_argument("--width", type=int, default=1920, help="requested width (default: 1920)")
    parser.add_argument("--height", type=int, default=1080, help="requested height (default: 1080)")
    parser.add_argument("--no-window", action="store_true", help="do not show the snapshots")
    args = parser.parse_args()

    print(
        f"probing webcam indices 0-{args.max_index - 1} (requesting {args.width}x{args.height}) ..."
    )
    cameras = list_cameras(args.max_index, args.width, args.height, keep_frame=True)
    if not cameras:
        print("no camera found (connected? used by another program?)")
        return 1

    print(f"\n{'--source':>8}  {'size':>9}  {'name':<24}  note")
    for c in cameras:
        note = BLANK_NOTE if _blank(c) else ""
        print(f"{c.index:>8}  {c.size[0]:>4}x{c.size[1]:<4}  {c.name or '-':<24}  {note}")
    if sys.platform.startswith("win") and not any(c.name for c in cameras):
        print("(device names: install the optional 'pygrabber' package)")

    live = [c for c in cameras if not _blank(c)] or cameras
    skipped = "" if len(live) == len(cameras) else " (blank ones left out)"
    print(f"\nrun them{skipped}:")
    print("  uv run python mvp/run_system.py " + " ".join(f"--source {c.index}" for c in live))
    print("\nor put them in config/heatguard.toml:")
    print("\n\n".join(_config_block(i, c, args) for i, c in enumerate(live)))

    if not args.no_window:
        cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)
        cv2.imshow(TITLE, _snapshots(cameras))
        cv2.waitKey(0)
        cv2.destroyAllWindows()
    return 0


def _blank(c: CameraInfo) -> bool:
    """One flat color (virtual camera without a source, covered lens, ...)."""
    if c.frame is None:
        return False
    per_channel = c.frame.reshape(-1, c.frame.shape[-1]).std(axis=0)
    return float(per_channel.max()) < BLANK_STD


def _config_block(i: int, c: CameraInfo, args: argparse.Namespace) -> str:
    name = (c.name or f"Camera {c.index}").replace("\\", "\\\\").replace('"', '\\"')
    return "\n".join(
        [
            "[[cameras]]",
            f'camera_id = "cam-{i}"',
            f"source = {c.index}",
            f'name = "{name}"',
            f"width = {args.width}",
            f"height = {args.height}",
        ]
    )


def _snapshots(cameras: list[CameraInfo]):
    cells = []
    for c in cameras:
        assert c.frame is not None
        cell = fit(c.frame, CELL)
        label = [f"--source {c.index}  {c.size[0]}x{c.size[1]}"]
        if c.name:
            label.append(c.name)
        draw_lines(cell, label)
        cells.append(cell)
    return mosaic(cells, CELL)


if __name__ == "__main__":
    raise SystemExit(main())
