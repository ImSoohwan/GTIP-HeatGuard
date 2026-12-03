"""Saves the composited frames as a video whose duration matches real (or video) time."""

from pathlib import Path

import cv2
import numpy as np


class VideoSink:
    """Writes at ``fps``. When analysis is slower than ``fps`` the last frame is repeated, so a
    minute of monitoring is a minute of video. Frames are resized to the first frame's size
    (the layout changes when the panel is toggled)."""

    def __init__(self, path: Path, fps: float) -> None:
        if fps <= 0:
            raise ValueError("fps must be positive")
        self.path = path
        self.fps = fps
        self._writer: cv2.VideoWriter | None = None
        self._size: tuple[int, int] | None = None
        self._t0: float | None = None
        self.frames = 0

    def write(self, image: np.ndarray, t: float) -> None:
        if self._writer is None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            h, w = image.shape[:2]
            self._size = (w, h)
            fourcc = cv2.VideoWriter.fourcc(*"mp4v")
            self._writer = cv2.VideoWriter(str(self.path), fourcc, self.fps, self._size)
            if not self._writer.isOpened():
                raise RuntimeError(f"cannot write video: {self.path}")
            self._t0 = t
        assert self._size is not None and self._t0 is not None
        if (image.shape[1], image.shape[0]) != self._size:
            image = cv2.resize(image, self._size, interpolation=cv2.INTER_AREA)
        target = int((t - self._t0) * self.fps) + 1
        repeat = max(1, min(target - self.frames, int(self.fps * 3)))
        for _ in range(repeat):
            self._writer.write(image)
        self.frames += repeat

    def close(self) -> bool:
        """True if a video was written."""
        if self._writer is None:
            return False
        self._writer.release()
        self._writer = None
        return True
