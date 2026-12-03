"""Layer (3) skin-temperature deviation from other workers (thermal camera; dummy source now)."""

from heatguard_risk.layers.skin_temp.layer import (
    SkinTempConfig,
    SkinTempLayer,
    SkinTempReading,
    build_skin_temp_source,
)
from heatguard_risk.layers.skin_temp.scoring import DummyDeviationRamp
from heatguard_risk.layers.skin_temp.source import (
    DummySkinTempConfig,
    DummySkinTempSource,
    SkinTempSource,
)

__all__ = [
    "DummyDeviationRamp",
    "DummySkinTempConfig",
    "DummySkinTempSource",
    "SkinTempConfig",
    "SkinTempLayer",
    "SkinTempReading",
    "SkinTempSource",
    "build_skin_temp_source",
]
