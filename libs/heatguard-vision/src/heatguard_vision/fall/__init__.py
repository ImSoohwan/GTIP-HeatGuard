"""Fall detection: per-frame model adapter only (confirmation/alerts live in Shaun's worker)."""

from heatguard_vision.fall.model import (
    FALL_CLASS_ID,
    FallConfig,
    FallModel,
    YoloFallModel,
    fall_detections,
)

__all__ = ["FALL_CLASS_ID", "FallConfig", "FallModel", "YoloFallModel", "fall_detections"]
