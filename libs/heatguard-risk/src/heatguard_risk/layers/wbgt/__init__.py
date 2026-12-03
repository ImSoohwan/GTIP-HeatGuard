"""Layer (4) site WBGT (ESP32 station; dummy source now)."""

from heatguard_risk.layers.wbgt.layer import WbgtConfig, WbgtLayer, build_wbgt_source
from heatguard_risk.layers.wbgt.scoring import DummyWbgtRamp
from heatguard_risk.layers.wbgt.source import (
    DummyWbgtConfig,
    DummyWbgtSource,
    WbgtReading,
    WbgtSource,
)

__all__ = [
    "DummyWbgtConfig",
    "DummyWbgtRamp",
    "DummyWbgtSource",
    "WbgtConfig",
    "WbgtLayer",
    "WbgtReading",
    "WbgtSource",
    "build_wbgt_source",
]
