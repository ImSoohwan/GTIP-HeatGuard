"""Frame sources: webcams, RTSP streams and video files.

Two ways to read:

* :class:`LiveFrameReader` reads in a background thread and keeps only the newest frame, so slow
  analysis never builds up a backlog (live cameras). Video files are played at their native
  speed, which makes a file behave like a camera for demos.
* :class:`FileFrameReader` returns every frame of a video file with its video timestamp. Results
  do not depend on machine speed, so evaluation and tests are reproducible.

Both implement :class:`FrameSource`.
"""

import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

from heatguard_core import CameraId, Clock, HealthState, SystemClock

IS_WINDOWS = sys.platform.startswith("win")


@dataclass(frozen=True, slots=True)
class CameraConfig:
    camera_id: CameraId
    source: int | str
    """Webcam index, video file path, or stream URL (``rtsp://...``)."""
    name: str = ""
    """Display name; defaults to ``camera_id``."""
    width: int = 1920
    """Requested webcam resolution. Larger frames let tags be read from farther away."""
    height: int = 1080
    realtime: bool = True
    """Files only: True plays at native speed (latest frame), False reads every frame."""

    @property
    def display_name(self) -> str:
        return self.name or self.camera_id


@dataclass(frozen=True, slots=True, eq=False)
class Frame:
    image: np.ndarray
    """BGR image."""
    t: float
    """Seconds. Clock monotonic time for live sources, video time for deterministic files."""
    seq: int
    """Increments with every frame read from the device or file."""


class FrameSource(Protocol):
    camera_id: CameraId

    def next_frame(self, timeout_s: float = 0.5) -> Frame | None:
        """The next frame not returned yet, or None if none arrived within ``timeout_s``."""
        ...

    @property
    def ended(self) -> bool:
        """True once a file has been fully read. Live sources never end."""
        ...

    def health(self) -> HealthState: ...

    def release(self) -> None: ...


def is_file_source(source: int | str) -> bool:
    return isinstance(source, str) and Path(source).is_file()


def open_capture(source: int | str) -> cv2.VideoCapture:
    if isinstance(source, int) and IS_WINDOWS:
        # DirectShow opens fast on Windows and its indices follow the device order.
        return cv2.VideoCapture(source, cv2.CAP_DSHOW)
    return cv2.VideoCapture(source)


class LiveFrameReader:
    """Background reader that keeps only the newest frame."""

    def __init__(
        self,
        config: CameraConfig,
        clock: Clock | None = None,
        reconnect_after_s: float = 3.0,
        stale_after_s: float = 2.0,
    ) -> None:
        self.camera_id = config.camera_id
        self._config = config
        self._clock = clock or SystemClock()
        self._is_file = is_file_source(config.source)
        self._reconnect_after_s = reconnect_after_s
        self._stale_after_s = stale_after_s
        self._cond = threading.Condition()
        self._frame: Frame | None = None
        self._returned_seq = -1
        self._seq = 0
        self._ended = False
        self._running = True
        self.reconnect_attempts = 0
        self.last_error: str | None = None

        self._cap = self._open()
        if not self._cap.isOpened():
            self._cap.release()
            raise RuntimeError(f"cannot open camera source: {config.source!r}")
        self._file_fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        self._thread = threading.Thread(
            target=self._loop, name=f"camera-{self.camera_id}", daemon=True
        )
        self._thread.start()

    def _open(self) -> cv2.VideoCapture:
        cap = open_capture(self._config.source)
        if isinstance(self._config.source, int):
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._config.width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._config.height)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def _loop(self) -> None:
        next_t = time.monotonic()
        failing_since: float | None = None
        while self._running:
            ok, image = self._cap.read()
            if not ok:
                if self._is_file:
                    with self._cond:
                        self._ended = True
                        self._cond.notify_all()
                    return
                failing_since = failing_since or time.monotonic()
                if time.monotonic() - failing_since > self._reconnect_after_s:
                    self._reconnect()
                    failing_since = None
                time.sleep(0.01)
                continue
            failing_since = None
            with self._cond:
                self._seq += 1
                self._frame = Frame(image, self._clock.monotonic(), self._seq)
                self._cond.notify_all()
            if self._is_file and self._config.realtime:
                next_t += 1.0 / self._file_fps
                time.sleep(max(0.0, next_t - time.monotonic()))

    def _reconnect(self) -> None:
        self.reconnect_attempts += 1
        self.last_error = "no frames; reconnecting"
        self._cap.release()
        self._cap = self._open()

    def next_frame(self, timeout_s: float = 0.5) -> Frame | None:
        deadline = time.monotonic() + timeout_s
        with self._cond:
            while self._frame is None or self._frame.seq == self._returned_seq:
                remaining = deadline - time.monotonic()
                if self._ended or remaining <= 0:
                    return None
                self._cond.wait(remaining)
            self._returned_seq = self._frame.seq
            return self._frame

    @property
    def ended(self) -> bool:
        with self._cond:
            return self._ended and (self._frame is None or self._frame.seq == self._returned_seq)

    def health(self) -> HealthState:
        with self._cond:
            if not self._running or self._ended:
                return "stopped"
            if self._frame is None:
                return "connecting"
            if self._clock.monotonic() - self._frame.t > self._stale_after_s:
                return "stale"
            return "live"

    def release(self) -> None:
        self._running = False
        self._thread.join(timeout=2.0)
        self._cap.release()


class FileFrameReader:
    """Reads every frame of a video file; ``Frame.t`` is the video timestamp in seconds."""

    def __init__(self, config: CameraConfig) -> None:
        if not is_file_source(config.source):
            raise FileNotFoundError(f"video file not found: {config.source!r}")
        self.camera_id = config.camera_id
        self._cap = cv2.VideoCapture(str(config.source))
        if not self._cap.isOpened():
            raise RuntimeError(f"cannot open video file: {config.source!r}")
        self.fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
        self._seq = 0
        self._ended = False

    def next_frame(self, timeout_s: float = 0.5) -> Frame | None:
        if self._ended:
            return None
        ok, image = self._cap.read()
        if not ok:
            self._ended = True
            return None
        self._seq += 1
        # Frame index / fps is exact and monotonic; container timestamps can jitter.
        return Frame(image, (self._seq - 1) / self.fps, self._seq)

    @property
    def ended(self) -> bool:
        return self._ended

    def health(self) -> HealthState:
        return "stopped" if self._ended else "live"

    def release(self) -> None:
        self._cap.release()


def open_source(config: CameraConfig, clock: Clock | None = None) -> FrameSource:
    """Pick the reader for a camera config (deterministic reader for non-realtime files)."""
    if is_file_source(config.source) and not config.realtime:
        return FileFrameReader(config)
    return LiveFrameReader(config, clock)


@dataclass(frozen=True, slots=True)
class CameraInfo:
    index: int
    name: str
    """DirectShow device name (Windows with ``pygrabber`` installed), else empty."""
    size: tuple[int, int]
    """Frame size actually delivered after requesting ``width`` x ``height``."""
    frame: np.ndarray | None = field(default=None, compare=False, repr=False)
    """First frame (only with ``keep_frame=True``)."""


def list_cameras(
    max_index: int = 10, width: int = 1920, height: int = 1080, keep_frame: bool = False
) -> list[CameraInfo]:
    """Probe webcam indices ``0..max_index-1`` and return those that deliver a frame."""
    try:
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_SILENT)
    except AttributeError:
        pass
    names = _device_names()
    found: list[CameraInfo] = []
    for index in range(max_index):
        cap = open_capture(index)
        try:
            if not cap.isOpened():
                continue
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            ok, frame = cap.read()
            if ok:
                size = (
                    int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                    int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                )
                name = names[index] if index < len(names) else ""
                found.append(CameraInfo(index, name, size, frame if keep_frame else None))
        finally:
            cap.release()
    return found


def _device_names() -> list[str]:
    """DirectShow device names on Windows if the optional ``pygrabber`` package is installed."""
    if not IS_WINDOWS:
        return []
    try:
        from pygrabber.dshow_graph import FilterGraph  # type: ignore[import-not-found]
    except ImportError:
        return []
    try:
        return list(FilterGraph().get_input_devices())
    except Exception:  # device enumeration is best effort
        return []
