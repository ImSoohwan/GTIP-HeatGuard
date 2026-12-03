"""Worker identification: the dashboard output and the identity events.

The events are produced by ``heatguard_vision.identity.IdentityResolver`` and consumed by the
work-time ledger in ``heatguard_risk``. They live here so that the risk layers do not depend on
the vision package.
"""

from dataclasses import dataclass
from datetime import datetime

from heatguard_core.types import CameraId, SessionId, TrackKey, WorkerId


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


@dataclass(frozen=True, slots=True)
class WorkerAssignment:
    """The worker a track belongs to in one analyzed frame."""

    worker_id: WorkerId
    session_id: SessionId
    tag_id: int
    confidence: float
    """Share of this track's (decayed) tag votes that agree with ``tag_id``."""


# --------------------------------------------------------------------------- identity events
# Times are monotonic seconds of the clock that drives the resolver.


@dataclass(frozen=True, slots=True)
class SessionStarted:
    worker_id: WorkerId
    session_id: SessionId
    t: float


@dataclass(frozen=True, slots=True)
class Bound:
    """``track`` now belongs to the worker. Pending time since ``since_t`` belongs to it too."""

    track: TrackKey
    worker_id: WorkerId
    session_id: SessionId
    since_t: float


@dataclass(frozen=True, slots=True)
class Released:
    """``track`` no longer belongs to ``worker_id`` (duplicate in the same camera, or switch)."""

    track: TrackKey
    worker_id: WorkerId


@dataclass(frozen=True, slots=True)
class Merged:
    """Unidentified track ``source`` was continued by ``target``; its history moves over."""

    source: TrackKey
    target: TrackKey


@dataclass(frozen=True, slots=True)
class Expired:
    """``track`` left the camera. ``worker_id`` is None if it was never identified."""

    track: TrackKey
    worker_id: WorkerId | None


@dataclass(frozen=True, slots=True)
class Discarded:
    """Unidentified ``track`` will never be continued; its pending history can be dropped."""

    track: TrackKey


type IdentityEvent = SessionStarted | Bound | Released | Merged | Expired | Discarded
