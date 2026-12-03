"""Smoke tests with the real models. Skipped when the model files are not downloaded."""

from pathlib import Path

import numpy as np
import pytest

from heatguard_core import BBox, RuntimePaths
from heatguard_vision.models import resolve_model
from heatguard_vision.person import PersonTrackerConfig
from heatguard_vision.pose import PoseConfig

pytestmark = pytest.mark.models


def model_path(name: str) -> Path:
    path = resolve_model(name, RuntimePaths.from_env().models_dir)
    if not path.is_file():
        pytest.skip(f"model not downloaded: {path}")
    return path


def test_person_tracker_runs_on_blank_frame() -> None:
    from heatguard_vision.person import YoloPersonTracker

    tracker = YoloPersonTracker(model_path(PersonTrackerConfig().model))
    assert tracker.track(np.zeros((480, 640, 3), np.uint8)) == []


def test_pose_estimator_returns_none_without_person() -> None:
    from heatguard_vision.pose import MediaPipePoseEstimator

    estimator = MediaPipePoseEstimator(model_path(PoseConfig().model))
    try:
        assert (
            estimator.estimate(np.zeros((480, 640, 3), np.uint8), BBox(100, 50, 300, 450)) is None
        )
    finally:
        estimator.close()


def test_missing_model_raises(tmp_path: Path) -> None:
    from heatguard_vision.person import YoloPersonTracker

    with pytest.raises(FileNotFoundError, match="fetch_models"):
        YoloPersonTracker(tmp_path / "missing.pt")


def test_fall_model_runs_on_blank_frame() -> None:
    from heatguard_vision.fall import FallConfig, YoloFallModel

    model = YoloFallModel(model_path(FallConfig().model))
    assert model.detect_falls(np.zeros((480, 640, 3), np.uint8)) == []


def test_missing_fall_model_raises(tmp_path: Path) -> None:
    from heatguard_vision.fall import YoloFallModel

    with pytest.raises(FileNotFoundError, match="fall model not found"):
        YoloFallModel(tmp_path / "missing.pt")
