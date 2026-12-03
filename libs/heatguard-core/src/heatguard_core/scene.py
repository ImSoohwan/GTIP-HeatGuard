"""Snapshot of the whole system at one moment: the only input of the visualization.

The pipeline builds a :class:`SceneState` after every analysis tick; ``heatguard_viz`` draws
it on top of the camera frames. Fields that a disabled layer cannot fill stay ``None`` /
UNAVAILABLE and are rendered as "N/A", never guessed.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from heatguard_core.detections import Detection
from heatguard_core.health import HealthState
from heatguard_core.layers import LayerName, LayerScore, RiskIndex, ScoreStatus
from heatguard_core.pose import Keypoints
from heatguard_core.types import BBox, CameraId, SessionId, TagRead, TrackKey, WorkerId
from heatguard_core.workload import WorkloadLevel


@dataclass(frozen=True, slots=True, eq=False)
class TrackState:
    """One tracked person in one camera."""

    key: TrackKey
    box: BBox
    keypoints: Keypoints | None = None
    tags: tuple[TagRead, ...] = ()
    """Tags read on this person in this frame."""
    worker_id: WorkerId | None = None
    """None while the person is still unidentified."""
    session_id: SessionId | None = None
    level: WorkloadLevel | None = None
    """None while the intensity is still being measured."""
    intensity: float | None = None


@dataclass(frozen=True, slots=True)
class CameraState:
    camera_id: CameraId
    name: str
    health: HealthState
    analysis_hz: float
    """Measured analysis rate."""
    target_hz: float
    """Configured analysis rate."""
    tracks: tuple[TrackState, ...] = ()
    falls: tuple[Detection, ...] = ()


@dataclass(frozen=True, slots=True)
class WorkerState:
    """Per-worker summary across all cameras."""

    worker_id: WorkerId
    tag_id: int
    session_id: SessionId
    visible: bool
    camera_ids: tuple[CameraId, ...]
    """Cameras that currently see the worker."""
    absent_s: float
    """Seconds since the worker was last seen (0 while visible)."""
    level: WorkloadLevel | None
    intensity: float | None
    work_seconds: Mapping[WorkloadLevel, float]
    """Accumulated work time of the current session, per intensity level."""
    layer_scores: Mapping[LayerName, LayerScore]
    risk: RiskIndex
    skin_temp_deviation_c: float | None = None

    @property
    def total_work_seconds(self) -> float:
        return float(sum(self.work_seconds.values()))


@dataclass(frozen=True, slots=True)
class SiteState:
    """Site-wide values (not tied to one worker)."""

    wbgt_c: float | None = None
    wbgt_status: ScoreStatus = ScoreStatus.UNAVAILABLE


@dataclass(frozen=True, slots=True)
class SceneState:
    observed_at: datetime
    cameras: tuple[CameraState, ...] = ()
    workers: tuple[WorkerState, ...] = ()
    site: SiteState = field(default_factory=SiteState)

    def camera(self, camera_id: CameraId) -> CameraState | None:
        return next((c for c in self.cameras if c.camera_id == camera_id), None)

    def worker(self, worker_id: WorkerId) -> WorkerState | None:
        return next((w for w in self.workers if w.worker_id == worker_id), None)
