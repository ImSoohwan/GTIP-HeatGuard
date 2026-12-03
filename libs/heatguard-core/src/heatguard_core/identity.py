"""Worker identification output shared with the dashboard."""

from dataclasses import dataclass
from datetime import datetime

from heatguard_core.types import CameraId, SessionId, WorkerId


@dataclass(frozen=True, slots=True)
class WorkerDetection:
    """A person in one camera frame who has been identified through an AprilTag."""

    worker_id: WorkerId
    session_id: SessionId
    tag_id: int
    camera_id: CameraId
    track_id: int
    box: tuple[int, int, int, int]
    """x1, y1, x2, y2 in pixels, same convention as the dashboard ``Detection.box``."""
    confidence: float
    """Share of recent tag votes that agree with ``tag_id`` (0-1)."""
    observed_at: datetime
