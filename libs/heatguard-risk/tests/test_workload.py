"""Work intensity: motion state, classification, per-worker layer (synthetic poses)."""

import pytest
from risk_helpers import BOX, pose, shifted, waving

from heatguard_core import (
    BBox,
    FakeClock,
    Joint,
    LayerName,
    ScoreStatus,
    TrackKey,
    WorkerAssignment,
    WorkloadLevel,
)
from heatguard_risk.layers.workload import (
    LevelThresholds,
    MotionConfig,
    MotionState,
    PersonPose,
    TrackWorkloadEstimator,
    WorkloadConfig,
    WorkloadLayer,
    classify,
)

DT = 1 / 6  # 6 Hz analysis rate
CFG = MotionConfig()


def run(frames: int, make_pose, box_at=lambda i: BOX, config: MotionConfig = CFG) -> MotionState:
    state = MotionState()
    for i in range(frames):
        state.update(i * DT, make_pose(i), box_at(i), config)
    return state


def test_standing_still_is_zero_intensity() -> None:
    state = run(18, lambda i: pose())
    assert state.intensity(17 * DT, CFG) == 0.0


def test_intensity_is_none_until_half_a_window() -> None:
    state = MotionState()
    for i in range(6):  # 0 .. 0.83 s
        state.update(i * DT, pose(), BOX, CFG)
        assert state.intensity(i * DT, CFG) is None
    state.update(6 * DT, pose(), BOX, CFG)  # 1.0 s = half of the 2 s window
    assert state.intensity(6 * DT, CFG) == 0.0


def test_arm_work_raises_intensity() -> None:
    state = run(18, lambda i: waving(i, amplitude=60.0))  # wrists move 0.2 body heights
    intensity = state.intensity(17 * DT, CFG)
    assert intensity is not None and intensity > CFG.deadband
    assert classify(intensity, LevelThresholds()) is not WorkloadLevel.LIGHT


def test_body_weight_controls_walking() -> None:
    walk = (lambda i: pose(dx=20.0 * i), lambda i: shifted(BOX, 20.0 * i))
    only_limbs = run(18, *walk, config=MotionConfig(body_weight=0.0))
    only_body = run(18, *walk, config=MotionConfig(body_weight=1.0))
    assert only_limbs.intensity(17 * DT, CFG) == pytest.approx(0.0, abs=1e-9)
    assert only_body.intensity(17 * DT, CFG) > 0.3  # ~20 px / 300 px per 1/6 s


def test_jitter_below_deadband_is_ignored() -> None:
    state = run(18, lambda i: pose(dx=2.0 * (i % 2)), lambda i: shifted(BOX, 2.0 * (i % 2)))
    assert state.intensity(17 * DT, CFG) == 0.0


def test_center_kind_change_is_not_counted_as_motion() -> None:
    # hips disappear at frame 9: center jumps from hips to shoulders (100 px)
    state = run(18, lambda i: pose(hidden=(Joint.L_HIP, Joint.R_HIP) if i >= 9 else ()))
    assert state.intensity(17 * DT, CFG) == 0.0


def test_reset_reference_skips_the_jump() -> None:
    state = run(9, lambda i: pose())
    state.reset_reference()
    for i in range(9, 18):
        state.update(i * DT, pose(dx=200.0), shifted(BOX, 200.0), CFG)
    assert state.intensity(17 * DT, CFG) == 0.0


def test_classify_boundaries() -> None:
    th = LevelThresholds(0.08, 0.20)
    assert classify(None, th) is None
    assert classify(0.0, th) is WorkloadLevel.LIGHT
    assert classify(0.08, th) is WorkloadLevel.MODERATE
    assert classify(0.1999, th) is WorkloadLevel.MODERATE
    assert classify(0.20, th) is WorkloadLevel.HEAVY
    with pytest.raises(ValueError):
        LevelThresholds(0.2, 0.1)


def test_estimator_tracks_people_independently_and_survives_missing_pose() -> None:
    est = TrackWorkloadEstimator("cam-0")
    for i in range(18):
        out = est.update(
            i * DT,
            [
                PersonPose(1, BOX, pose()),
                PersonPose(2, shifted(BOX, 300), None if i % 3 == 0 else waving(i)),
            ],
        )
    levels = {r.track: r.level for r in out}
    assert levels[TrackKey("cam-0", 1)] is WorkloadLevel.LIGHT
    assert levels[TrackKey("cam-0", 2)] is not None
    assert out[0].keypoints is not None and out[0].body_height == 300


# --------------------------------------------------------------------------- layer


def assign(worker: str = "W-001") -> WorkerAssignment:
    return WorkerAssignment(worker, f"{worker}/1", int(worker[2:]), 1.0)


def feed(layer: WorkloadLayer, cam: str, box: BBox, frames: range, worker: str = "W-001"):
    for i in frames:
        layer.update(cam, i * DT, [PersonPose(1, box, pose())], {TrackKey(cam, 1): assign(worker)})


def test_layer_score_lifecycle() -> None:
    clock = FakeClock()
    layer = WorkloadLayer(clock=clock)
    s = layer.score("W-001", 0.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.layer is LayerName.WORKLOAD
    feed(layer, "cam-0", BOX, range(3))  # still measuring
    assert layer.score("W-001", 2 * DT).status is ScoreStatus.UNAVAILABLE
    feed(layer, "cam-0", BOX, range(3, 12))
    s = layer.score("W-001", 11 * DT)
    assert (s.status, s.score) == (ScoreStatus.OK, 30.0)
    assert s.policy_id.startswith("workload.level_table@provisional")
    # level is held for level_hold_s (5 s) after the last measurement, then UNAVAILABLE
    assert layer.score("W-001", 11 * DT + 4.9).status is ScoreStatus.OK
    late = layer.score("W-001", 11 * DT + 5.1)
    assert late.status is ScoreStatus.UNAVAILABLE and late.reason == "not measured recently"


def test_representative_is_the_closest_camera() -> None:
    layer = WorkloadLayer()
    small = BBox(100, 100, 150, 250)
    for i in range(12):
        t = i * DT
        layer.update("cam-0", t, [PersonPose(1, small, pose())], {TrackKey("cam-0", 1): assign()})
        layer.update("cam-1", t, [PersonPose(4, BOX, pose())], {TrackKey("cam-1", 4): assign()})
    obs = layer.observation("W-001", 11 * DT)
    assert obs is not None and obs.camera_id == "cam-1" and obs.level is WorkloadLevel.LIGHT
    assert layer.representative_level("W-001", 11 * DT) is WorkloadLevel.LIGHT
    assert layer.representative_level("W-001", 11 * DT + 1.0) is None  # outside pick window


def test_unidentified_tracks_do_not_create_workers() -> None:
    layer = WorkloadLayer()
    for i in range(12):
        layer.update("cam-0", i * DT, [PersonPose(1, BOX, pose())], {TrackKey("cam-0", 1): None})
    s = layer.score("W-001", 2.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.reason == "workload not measured yet"


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        MotionConfig(body_weight=1.5)
    with pytest.raises(ValueError):
        WorkloadConfig(level_hold_s=0)
