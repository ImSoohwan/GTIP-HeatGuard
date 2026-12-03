"""Work-intensity level and the per-worker observation shared with the dashboard."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from heatguard_core.types import CameraId, WorkerId


class WorkloadLevel(StrEnum):
    """Values match ``wbgt_pilot.heat.Workload`` (which also has ``very_heavy``)."""

    LIGHT = "light"
    MODERATE = "moderate"
    HEAVY = "heavy"


@dataclass(frozen=True, slots=True)
class WorkloadObservation:
    """Current work intensity of one worker, as seen by the best camera."""

    worker_id: WorkerId
    camera_id: CameraId
    level: WorkloadLevel
    intensity: float
    """Body-height-normalized motion per second, averaged over ``window_seconds``."""
    window_seconds: float
    observed_at: datetime
