"""Small value types shared by every HeatGuard package."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

type WorkerId = str
"""Stable worker identifier, e.g. ``"W-002"``. Never a name or other personal data."""

type SessionId = str
"""Work session of a worker, e.g. ``"W-002/1"``. A new one starts after a long absence."""

type CameraId = str
"""Camera / video source identifier, e.g. ``"cam-0"``. Matches the dashboard ``source_id``."""


@dataclass(frozen=True, slots=True, order=True)
class TrackKey:
    """One person track inside one camera (tracker IDs are only unique per camera)."""

    camera_id: CameraId
    track_id: int

    def __str__(self) -> str:
        return f"{self.camera_id}:{self.track_id}"


@dataclass(frozen=True, slots=True)
class BBox:
    """Axis-aligned box in frame pixels, (x1, y1) top-left and (x2, y2) bottom-right."""

    x1: float
    y1: float
    x2: float
    y2: float

    def __post_init__(self) -> None:
        if self.x2 < self.x1 or self.y2 < self.y1:
            raise ValueError(f"invalid box: {self}")

    @classmethod
    def from_xyxy(cls, values: Sequence[float]) -> "BBox":
        x1, y1, x2, y2 = (float(v) for v in values)
        return cls(x1, y1, x2, y2)

    @property
    def width(self) -> float:
        return self.x2 - self.x1

    @property
    def height(self) -> float:
        return self.y2 - self.y1

    @property
    def center(self) -> tuple[float, float]:
        return (self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2

    def as_int_tuple(self) -> tuple[int, int, int, int]:
        """Integer (x1, y1, x2, y2), the shape used by the dashboard ``Detection.box``."""
        return int(self.x1), int(self.y1), int(self.x2), int(self.y2)

    def clip(self, width: int, height: int) -> "BBox":
        """Clamp the box to a ``width`` x ``height`` frame."""
        return BBox(
            min(max(self.x1, 0.0), width),
            min(max(self.y1, 0.0), height),
            min(max(self.x2, 0.0), width),
            min(max(self.y2, 0.0), height),
        )


@dataclass(frozen=True, slots=True, eq=False)
class TagRead:
    """One AprilTag read in a frame. ``corners`` is a (4, 2) float array in frame pixels."""

    tag_id: int
    corners: np.ndarray
    family: str = "tag36h11"

    def __post_init__(self) -> None:
        if np.shape(self.corners) != (4, 2):
            raise ValueError(f"tag corners must have shape (4, 2), got {np.shape(self.corners)}")

    @property
    def center(self) -> tuple[float, float]:
        cx, cy = np.asarray(self.corners, dtype=np.float64).mean(axis=0)
        return float(cx), float(cy)
