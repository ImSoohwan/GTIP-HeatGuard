"""Fall adapter without the model: class filter and config validation."""

import pytest

from heatguard_core import Detection
from heatguard_vision.fall import FALL_CLASS_ID, FallConfig, fall_detections


def test_only_the_fall_class_is_kept() -> None:
    dets = [
        Detection(None, 0, 0.9, (0, 0, 10, 10)),
        Detection(None, 1, 0.8, (5, 5, 20, 20)),
    ]
    assert fall_detections(dets) == [dets[0]]
    assert fall_detections(dets, fall_class_id=1) == [dets[1]]
    assert FALL_CLASS_ID == FallConfig().fall_class_id == 0


def test_config_defaults_and_validation() -> None:
    cfg = FallConfig()
    assert (cfg.confidence, cfg.image_size) == (0.75, 640)  # legacy detect_fall.py values
    with pytest.raises(ValueError):
        FallConfig(confidence=1.5)
