from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from wbgt_pilot.workload import WorkloadObservation, WorkloadStore
from wbgt_worker.work_intensity import MotionState


def test_score_normalizes_motion_and_expires_after_pose_gap():
    state = MotionState(0.0)
    visibility = np.ones(12)
    assert state.update(0.0, np.zeros((12, 2)), visibility, 100) is None
    for step in range(1, 6):
        time = step * 0.2
        score = state.update(time, np.full((12, 2), step * 3), visibility, 100)
    assert score == pytest.approx(0.2083, abs=0.005)
    assert state.update(4.0, np.ones((12, 2)) * 100, visibility, 100) is None


def test_motion_below_deadband_is_zero_and_low_visibility_is_missing():
    points = np.zeros((12, 2))
    state = MotionState(0.0)
    state.update(0, points, np.zeros(12), 100)
    assert state.update(1, points, np.ones(12), 100) is None
    assert state.update(2, points + 0.1, np.ones(12), 100) == 0.0


@pytest.mark.parametrize(("score", "level"), [(0, "light"), (0.08, "moderate"), (0.20, "heavy")])
def test_archive_thresholds(score, level):
    assert WorkloadObservation("camera", datetime.now(UTC), "model", score).level == level


def test_store_filters_camera_time_and_invalidates_observations(tmp_path):
    store = WorkloadStore(tmp_path)
    now = datetime.now(UTC)
    max_age = timedelta(seconds=5)
    assert store.current("camera", now, max_age) is None
    store.publish("camera", now, "model", 0.15)
    store.publish("camera", now - timedelta(seconds=1), "model", 0.40)
    assert store.current("camera", now, max_age).score == 0.15
    assert store.current("other", now, max_age) is None
    assert store.current("camera", now + timedelta(seconds=6), max_age) is None
    assert store.current("camera", now - timedelta(seconds=1), max_age) is None
    store.publish("camera", now, "model", None)
    assert store.current("camera", now, max_age) is None
