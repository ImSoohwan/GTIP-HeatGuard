"""Generic object detection, same shape as ``wbgt_worker.model.Detection``."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Detection:
    track_id: int | None
    class_id: int
    confidence: float
    box: tuple[int, int, int, int]
    """x1, y1, x2, y2 in pixels."""
