"""System configuration: one TOML file (``config/heatguard.toml``) -> :class:`SystemConfig`.

Every section maps to the ``*Config`` dataclass of the module it configures; omitted keys keep
the defaults (the legacy values). Unknown keys are errors. See
``config/heatguard.example.toml`` for a commented example.
"""

from dataclasses import dataclass, field
from pathlib import Path

from heatguard_core import from_mapping, load_toml
from heatguard_risk.fusion import FusionConfig
from heatguard_risk.layers.skin_temp import SkinTempConfig
from heatguard_risk.layers.wbgt import WbgtConfig
from heatguard_risk.layers.work_time import WorkTimeConfig
from heatguard_risk.layers.workload import WorkloadConfig
from heatguard_risk.scoring import PolicySpec
from heatguard_vision.apriltag import AprilTagConfig
from heatguard_vision.camera import CameraConfig
from heatguard_vision.fall import FallConfig
from heatguard_vision.identity import IdentityConfig
from heatguard_vision.person import PersonTrackerConfig
from heatguard_vision.pose import PoseConfig
from heatguard_viz import OverlayOptions


@dataclass(frozen=True, slots=True)
class AnalysisConfig:
    rate_hz: float = 6.0
    """Analysis rate per camera. The workload thresholds are tuned for 6 Hz."""
    every_frame: bool = False
    """Video files only: analyze at video time, independent of machine speed (reproducible)."""
    sensor_poll_s: float = 1.0
    """How often the skin-temperature and WBGT sources are polled."""
    fall_detection: bool = False
    """Run the fall model on every analyzed frame (overlay only; ~2x slower on CPU)."""

    def __post_init__(self) -> None:
        if self.rate_hz <= 0 or self.sensor_poll_s <= 0:
            raise ValueError("rate_hz and sensor_poll_s must be positive")


@dataclass(frozen=True, slots=True)
class ScoringConfig:
    workload: PolicySpec = field(default_factory=lambda: PolicySpec("level_table"))
    work_time: PolicySpec = field(default_factory=lambda: PolicySpec("linear_ramp"))
    skin_temp: PolicySpec = field(default_factory=lambda: PolicySpec("dummy_ramp"))
    wbgt: PolicySpec = field(default_factory=lambda: PolicySpec("dummy_ramp"))


@dataclass(frozen=True, slots=True)
class OutputConfig:
    record: Path | None = None
    """Save the composited video here (relative paths: inside HEATGUARD_OUTPUT_DIR)."""
    csv: Path | None = None
    """Write per-session work times here when the run ends."""


@dataclass(frozen=True, slots=True)
class SystemConfig:
    cameras: tuple[CameraConfig, ...] = ()
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    person: PersonTrackerConfig = field(default_factory=PersonTrackerConfig)
    pose: PoseConfig = field(default_factory=PoseConfig)
    apriltag: AprilTagConfig = field(default_factory=AprilTagConfig)
    fall: FallConfig = field(default_factory=FallConfig)
    identity: IdentityConfig = field(default_factory=IdentityConfig)
    workload: WorkloadConfig = field(default_factory=WorkloadConfig)
    work_time: WorkTimeConfig = field(default_factory=WorkTimeConfig)
    skin_temp: SkinTempConfig = field(default_factory=SkinTempConfig)
    wbgt: WbgtConfig = field(default_factory=WbgtConfig)
    scoring: ScoringConfig = field(default_factory=ScoringConfig)
    fusion: FusionConfig = field(default_factory=FusionConfig)
    overlay: OverlayOptions = field(default_factory=OverlayOptions)
    output: OutputConfig = field(default_factory=OutputConfig)

    def __post_init__(self) -> None:
        ids = [c.camera_id for c in self.cameras]
        if len(ids) != len(set(ids)):
            raise ValueError("camera_id values must be unique")


def load_system_config(path: Path) -> SystemConfig:
    """Load and validate a TOML file; errors name the offending key (``ConfigError``)."""
    return from_mapping(SystemConfig, load_toml(path))
