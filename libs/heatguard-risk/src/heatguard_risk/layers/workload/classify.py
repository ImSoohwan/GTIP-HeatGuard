"""Work intensity -> workload level."""

from dataclasses import dataclass

from heatguard_core import WorkloadLevel


@dataclass(frozen=True, slots=True)
class LevelThresholds:
    """Intensity boundaries (body heights per second). Legacy defaults, tuned at 6 Hz."""

    light_moderate: float = 0.08
    moderate_heavy: float = 0.20

    def __post_init__(self) -> None:
        if not 0.0 <= self.light_moderate < self.moderate_heavy:
            raise ValueError("need 0 <= light_moderate < moderate_heavy")


def classify(intensity: float | None, thresholds: LevelThresholds) -> WorkloadLevel | None:
    """None while the intensity is still being measured."""
    if intensity is None:
        return None
    if intensity < thresholds.light_moderate:
        return WorkloadLevel.LIGHT
    if intensity < thresholds.moderate_heavy:
        return WorkloadLevel.MODERATE
    return WorkloadLevel.HEAVY
