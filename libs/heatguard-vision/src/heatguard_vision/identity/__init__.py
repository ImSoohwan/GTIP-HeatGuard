"""Worker identification: AprilTag votes per track, stable worker IDs, work sessions."""

from heatguard_vision.identity.registry import (
    IdentityConfig,
    WorkerMapping,
    WorkerRegistry,
    default_worker_id,
)
from heatguard_vision.identity.resolver import (
    Bound,
    Discarded,
    Expired,
    IdentityEvent,
    IdentityResolver,
    IdentityUpdate,
    Merged,
    Released,
    SessionStarted,
    TrackObservation,
    WorkerAssignment,
    WorkerPresence,
)
from heatguard_vision.identity.service import (
    FrameIdentification,
    WorkerIdService,
    identify_persons,
)

__all__ = [
    "Bound",
    "Discarded",
    "Expired",
    "FrameIdentification",
    "IdentityConfig",
    "IdentityEvent",
    "IdentityResolver",
    "IdentityUpdate",
    "Merged",
    "Released",
    "SessionStarted",
    "TrackObservation",
    "WorkerAssignment",
    "WorkerIdService",
    "WorkerMapping",
    "WorkerPresence",
    "WorkerRegistry",
    "default_worker_id",
    "identify_persons",
]
