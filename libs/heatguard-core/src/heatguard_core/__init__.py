"""Shared types, config and clock for HeatGuard (no heavy dependencies)."""

from heatguard_core.clock import Clock, FakeClock, SystemClock
from heatguard_core.config import ConfigError, from_mapping, load_toml
from heatguard_core.detections import Detection
from heatguard_core.env import RuntimePaths
from heatguard_core.health import HealthState, SourceHealth
from heatguard_core.identity import (
    Bound,
    Discarded,
    Expired,
    IdentityEvent,
    Merged,
    Released,
    SessionStarted,
    WorkerAssignment,
    WorkerDetection,
)
from heatguard_core.layers import LayerName, LayerScore, RiskIndex, ScoreStatus
from heatguard_core.pose import NUM_JOINTS, SKELETON, Joint, Keypoints
from heatguard_core.scene import CameraState, SceneState, SiteState, TrackState, WorkerState
from heatguard_core.toml_edit import set_toml_values, update_toml_file
from heatguard_core.types import BBox, CameraId, SessionId, TagRead, TrackKey, WorkerId
from heatguard_core.workload import WorkloadLevel, WorkloadObservation

__version__ = "0.1.0"

__all__ = [
    "WorkerAssignment",
    "SessionStarted",
    "Released",
    "Merged",
    "IdentityEvent",
    "Expired",
    "Discarded",
    "Bound",
    "NUM_JOINTS",
    "SKELETON",
    "BBox",
    "CameraId",
    "CameraState",
    "Clock",
    "ConfigError",
    "Detection",
    "FakeClock",
    "HealthState",
    "Joint",
    "Keypoints",
    "LayerName",
    "LayerScore",
    "RiskIndex",
    "RuntimePaths",
    "SceneState",
    "ScoreStatus",
    "SessionId",
    "SiteState",
    "SourceHealth",
    "SystemClock",
    "TagRead",
    "TrackKey",
    "TrackState",
    "WorkerDetection",
    "WorkerId",
    "WorkerState",
    "WorkloadLevel",
    "WorkloadObservation",
    "from_mapping",
    "load_toml",
    "set_toml_values",
    "update_toml_file",
]
