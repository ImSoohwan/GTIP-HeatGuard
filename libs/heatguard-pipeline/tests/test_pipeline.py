"""End-to-end pipeline with fake tracker / pose / frame source (no models, no camera)."""

import csv
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

from heatguard_core import (
    BBox,
    ConfigError,
    Detection,
    FakeClock,
    Keypoints,
    LayerName,
    RuntimePaths,
    ScoreStatus,
    WorkloadLevel,
)
from heatguard_pipeline import (
    CSV_HEADER,
    AnalysisConfig,
    CameraAnalyzer,
    Models,
    SharedState,
    SystemConfig,
    SystemPipeline,
    build_system,
    check_models,
    load_system_config,
    write_sessions_csv,
)
from heatguard_risk.fusion import WeightedSumStrict
from heatguard_risk.layers.skin_temp import SkinTempConfig, SkinTempLayer
from heatguard_risk.layers.wbgt import WbgtConfig, WbgtLayer
from heatguard_risk.layers.work_time import SessionTime, WorkTimeLayer
from heatguard_risk.layers.workload import WorkloadLayer
from heatguard_vision.apriltag import AprilTagDetector, render_tag
from heatguard_vision.camera import CameraConfig, Frame
from heatguard_vision.fall import FallConfig
from heatguard_vision.identity import IdentityResolver
from heatguard_vision.person import PersonTrack
from heatguard_viz import Compositor, Layout, OverlayOptions

REPO = Path(__file__).resolve().parents[3]
BOX = BBox(100, 100, 200, 400)
RATE = 6.0


def frame_with_tag(tag_id: int) -> np.ndarray:
    image = np.full((480, 640, 3), 255, np.uint8)
    tag = cv2.cvtColor(render_tag(tag_id, size_px=40), cv2.COLOR_GRAY2BGR)
    image[110 : 110 + tag.shape[0], 130 : 130 + tag.shape[1]] = tag  # on the head of BOX
    return image


class FakeTracker:
    def track(self, image: np.ndarray) -> list[PersonTrack]:
        return [PersonTrack(1, BOX, 0.9)]


class FakePose:
    def estimate(self, image: np.ndarray, box: BBox) -> Keypoints:
        pts = np.array(
            [[130, 160], [170, 160], [125, 220], [175, 220], [125, 270], [175, 270],
             [135, 260], [165, 260], [135, 330], [165, 330], [135, 395], [165, 395]],
            np.float64,
        )  # fmt: skip
        return Keypoints(pts, np.ones(12))

    def close(self) -> None:
        pass


class FakeFall:
    def detect(self, image: np.ndarray) -> list[Detection]:
        return [Detection(None, 0, 0.9, (90, 300, 260, 400)), Detection(None, 1, 0.8, (0, 0, 5, 5))]


class FakeSource:
    def __init__(self, camera: CameraConfig, frames: int, tag_id: int) -> None:
        self.camera_id = camera.camera_id
        self._image = frame_with_tag(tag_id)
        self._n = frames
        self._i = 0

    def next_frame(self, timeout_s: float = 0.5) -> Frame | None:
        if self._i >= self._n:
            return None
        self._i += 1
        return Frame(self._image, (self._i - 1) / RATE, self._i)

    @property
    def ended(self) -> bool:
        return self._i >= self._n

    def health(self) -> str:
        return "stopped" if self.ended else "live"

    def release(self) -> None:
        pass


def make_system(
    frames: int = 60,
    dummy: bool = False,
    cameras: int = 1,
    tags: tuple[int, ...] = (5, 5),
    fall: bool = False,
) -> SystemPipeline:
    clock = FakeClock(start_utc=datetime(2026, 12, 3, tzinfo=UTC))
    workload = WorkloadLayer(clock=clock)
    shared = SharedState(
        IdentityResolver(),
        workload,
        WorkTimeLayer(levels=workload, clock=clock),
        __import__("threading").Lock(),
    )
    source = "dummy" if dummy else "none"
    return SystemPipeline(
        cameras=[CameraConfig(f"cam-{i}", f"clip{i}.mp4") for i in range(cameras)],
        shared=shared,
        skin_temp=SkinTempLayer(SkinTempConfig(source=source), clock=clock),
        wbgt=WbgtLayer(WbgtConfig(source=source), clock=clock),
        fusion=WeightedSumStrict(),
        clock=clock,
        open_source=lambda cam: FakeSource(cam, frames, tags[int(cam.camera_id[-1])]),
        make_analyzer=lambda cam_id: CameraAnalyzer(
            cam_id,
            Models(FakeTracker(), AprilTagDetector(), FakePose(), FakeFall() if fall else None),
            shared,
        ),
        rate_hz=RATE,
        sensor_poll_s=1.0,
    )


def run(system: SystemPipeline) -> None:
    system.start()
    for _ in range(200):
        if not system.running:
            break
        system.wait_for_update(0.05)
    system.stop()
    assert not system.running


def test_one_camera_identifies_measures_and_accumulates() -> None:
    system = make_system(frames=60)  # 10 s of video at 6 Hz
    run(system)
    scene, frames = system.snapshot()
    assert set(frames) == {"cam-0"}
    (w,) = scene.workers
    assert (w.worker_id, w.session_id, w.level) == ("W-005", "W-005/1", WorkloadLevel.LIGHT)
    assert 8.0 < w.total_work_seconds <= 10.0
    assert w.layer_scores[LayerName.WORKLOAD].score == 30.0
    # skin temp / WBGT have no source -> the fused risk index is UNAVAILABLE
    assert w.risk.status is ScoreStatus.UNAVAILABLE
    assert set(w.risk.missing_layers) == {LayerName.SKIN_TEMP, LayerName.WBGT}
    (cam,) = scene.cameras
    assert cam.tracks[0].worker_id == "W-005" and cam.tracks[0].tags
    assert cam.analysis_hz == pytest.approx(RATE, rel=0.05)
    assert scene.observed_at == datetime(2026, 12, 3, 0, 0, 9, 833333, tzinfo=UTC)  # video time


def test_dummy_sensors_give_dummy_risk_and_render() -> None:
    system = make_system(frames=60, dummy=True, cameras=2, tags=(5, 6))
    run(system)
    scene, frames = system.snapshot()
    assert [(w.worker_id, w.camera_ids) for w in scene.workers] == [
        ("W-005", ("cam-0",)),
        ("W-006", ("cam-1",)),
    ]
    for w in scene.workers:  # skin temp needs >= 2 workers: met here
        assert w.risk.status is ScoreStatus.DUMMY and w.risk.score is not None
        assert w.skin_temp_deviation_c is not None
    assert scene.site.wbgt_status is ScoreStatus.DUMMY
    assert {h.source_id for h in system.source_health()} == {"skin_temp:dummy", "wbgt:dummy"}
    image = Compositor(layout=Layout(cell=(320, 240))).render(frames, scene)
    assert image.shape == (44 + 240, 2 * 320 + 520, 3)


def test_same_tag_on_two_cameras_is_one_worker() -> None:
    system = make_system(frames=30, cameras=2)
    run(system)
    scene, _ = system.snapshot()
    (w,) = scene.workers
    assert w.worker_id == "W-005" and set(w.camera_ids) <= {"cam-0", "cam-1"}
    assert w.total_work_seconds <= 5.0  # time is credited once, not once per camera


def test_fall_boxes_reach_the_scene_and_the_video() -> None:
    off = make_system(frames=6)
    run(off)
    assert off.snapshot()[0].cameras[0].falls == ()
    system = make_system(frames=6, fall=True)
    run(system)
    scene, frames = system.snapshot()
    (cam,) = scene.cameras
    assert [d.class_id for d in cam.falls] == [0]  # the non-fall class is dropped
    options = OverlayOptions(fall=True, lang="ko")
    with_box = Compositor(options).render(frames, scene)
    without = Compositor(replace(options, fall=False)).render(frames, scene)
    assert not np.array_equal(with_box, without)


def test_camera_errors_are_reported_not_raised() -> None:
    system = make_system()
    system._workers[0]._make_analyzer = lambda cam_id: 1 / 0  # type: ignore[attr-defined]
    run(system)
    (status,) = system.status()
    assert status.finished and status.error and "ZeroDivisionError" in status.error


# --------------------------------------------------------------------------- config / builder


def test_example_config_loads() -> None:
    config = load_system_config(REPO / "config" / "heatguard.example.toml")
    assert [c.camera_id for c in config.cameras] == ["cam-0"]
    assert config.skin_temp.source == "none" and config.wbgt.source == "none"
    assert config.scoring.workload.params == {"light": 30, "moderate": 60, "heavy": 90}
    assert config.fall == FallConfig() and not config.analysis.fall_detection
    assert config.apriltag.head_fraction == 0.4


def test_config_errors_name_the_key(tmp_path: Path) -> None:
    path = tmp_path / "bad.toml"
    path.write_text("[analysis]\nrate_hz = 6\nspeed = 2\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="analysis"):
        load_system_config(path)
    path.write_text(
        '[[cameras]]\ncamera_id = "a"\nsource = 0\n[[cameras]]\ncamera_id = "a"\nsource = 1\n'
    )
    with pytest.raises(ConfigError, match="unique"):
        load_system_config(path)


def test_builder_checks(tmp_path: Path) -> None:
    paths = RuntimePaths(tmp_path / "models", tmp_path / "c.toml", tmp_path / "out")
    assert len(check_models(SystemConfig(), paths)) == 2
    with_fall = SystemConfig(analysis=AnalysisConfig(fall_detection=True))
    assert any("fall model" in m for m in check_models(with_fall, paths))
    webcam = SystemConfig(cameras=(CameraConfig("cam-0", 0),))
    with pytest.raises(ValueError, match="every_frame"):
        build_system(
            SystemConfig(
                cameras=webcam.cameras,
                analysis=AnalysisConfig(every_frame=True),
            ),
            paths,
        )
    with pytest.raises(ValueError, match="no cameras"):
        build_system(SystemConfig(), paths)


# --------------------------------------------------------------------------- csv


def test_sessions_csv_keeps_the_legacy_columns(tmp_path: Path) -> None:
    sessions = [
        SessionTime(
            "W-002",
            "W-002/1",
            0.0,
            {WorkloadLevel.LIGHT: 59.6, WorkloadLevel.MODERATE: 3600.4, WorkloadLevel.HEAVY: 0.0},
        ),
        SessionTime(
            "W-002",
            "W-002/2",
            5000.0,
            {WorkloadLevel.LIGHT: 1.0, WorkloadLevel.MODERATE: 0.0, WorkloadLevel.HEAVY: 2.0},
        ),
    ]
    path = tmp_path / "out" / "work_time.csv"
    write_sessions_csv(path, sessions, {"W-002": 2})
    rows = list(csv.reader(path.open(encoding="utf-8")))
    assert rows[0] == CSV_HEADER and CSV_HEADER[:6] == [
        "worker_id", "april_tag", "total_work_time",
        "low_intensity_time", "mid_intensity_time", "high_intensity_time",
    ]  # fmt: skip
    assert rows[1] == ["W-002", "tag_2", "01:01:00", "00:01:00", "01:00:00", "00:00:00", "W-002/1"]
    assert rows[2][-1] == "W-002/2"
