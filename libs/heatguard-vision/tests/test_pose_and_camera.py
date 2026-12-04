from pathlib import Path

import cv2
import numpy as np
import pytest

from heatguard_core import BBox
from heatguard_vision.camera import CameraConfig, FileFrameReader, LiveFrameReader, open_source
from heatguard_vision.pose import MEDIAPIPE_LANDMARKS, PoseConfig, crop_region


def test_mediapipe_landmark_mapping() -> None:
    assert MEDIAPIPE_LANDMARKS[0] == 11  # left shoulder
    assert MEDIAPIPE_LANDMARKS[6] == 23  # left hip
    assert MEDIAPIPE_LANDMARKS[-1] == 28  # right ankle


def test_crop_region_pads_clips_and_upscales_small_crops() -> None:
    r = crop_region(BBox(100, 100, 200, 200), (720, 1280), PoseConfig())
    assert (r.x1, r.y1, r.x2, r.y2) == (80, 80, 220, 220)
    assert r.scale == pytest.approx(256 / 140)
    r = crop_region(BBox(0, 0, 400, 700), (720, 1280), PoseConfig())
    assert (r.x1, r.y1, r.y2, r.scale) == (0, 0, 720, 1.0)


@pytest.fixture
def video(tmp_path: Path) -> Path:
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10.0, (64, 48))
    for i in range(5):
        writer.write(np.full((48, 64, 3), i * 40, np.uint8))
    writer.release()
    return path


def test_file_reader_returns_every_frame_with_video_time(video: Path) -> None:
    reader = FileFrameReader(CameraConfig("cam-f", str(video), realtime=False))
    frames = []
    while (frame := reader.next_frame()) is not None:
        frames.append(frame)
    reader.release()
    assert [f.t for f in frames] == pytest.approx([0.0, 0.1, 0.2, 0.3, 0.4])
    assert [f.seq for f in frames] == [1, 2, 3, 4, 5]
    assert reader.ended and reader.health() == "stopped"


def test_open_source_picks_reader(video: Path) -> None:
    deterministic = open_source(CameraConfig("a", str(video), realtime=False))
    assert isinstance(deterministic, FileFrameReader)
    deterministic.release()
    live = open_source(CameraConfig("b", str(video)))
    assert isinstance(live, LiveFrameReader)
    seen = 0
    while not live.ended:
        if live.next_frame(timeout_s=1.0) is not None:
            seen += 1
    live.release()
    assert 1 <= seen <= 5


def test_missing_file_fails_loudly(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        FileFrameReader(CameraConfig("x", str(tmp_path / "none.mp4"), realtime=False))


def test_yolo_input_is_never_larger_than_the_frame() -> None:
    from heatguard_vision.person import inference_size

    assert inference_size((480, 640, 3), 960) == 640
    assert inference_size((1080, 1920, 3), 960) == 960
    assert inference_size((470, 630, 3), 960) == 640  # rounded up to the stride
    assert inference_size((480, 640, 3), 960, upscale=True) == 960


class _FakeCapture:
    """Webcam stand-in: indices 0 and 2 exist, 2 only delivers 640x480."""

    def __init__(self, index: int) -> None:
        self.index = index
        self.size = {0: (1920, 1080), 2: (640, 480)}.get(index)

    def isOpened(self) -> bool:  # noqa: N802 (OpenCV API)
        return self.size is not None

    def set(self, prop: int, value: float) -> bool:
        return True

    def get(self, prop: int) -> float:
        assert self.size is not None
        return float(self.size[0] if prop == cv2.CAP_PROP_FRAME_WIDTH else self.size[1])

    def read(self) -> tuple[bool, np.ndarray]:
        assert self.size is not None
        return True, np.full((self.size[1], self.size[0], 3), self.index, np.uint8)

    def release(self) -> None:
        pass


def test_list_cameras_skips_missing_indices_and_keeps_frames(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from heatguard_vision.camera import list_cameras, source

    monkeypatch.setattr(source, "open_capture", _FakeCapture)
    monkeypatch.setattr(source, "_device_names", lambda: ["Front", "Back"])
    plain = list_cameras(max_index=4)
    assert [(c.index, c.name, c.size, c.frame) for c in plain] == [
        (0, "Front", (1920, 1080), None),
        (2, "", (640, 480), None),
    ]
    kept = list_cameras(max_index=4, keep_frame=True)
    assert [c.frame.shape for c in kept if c.frame is not None] == [(1080, 1920, 3), (480, 640, 3)]
