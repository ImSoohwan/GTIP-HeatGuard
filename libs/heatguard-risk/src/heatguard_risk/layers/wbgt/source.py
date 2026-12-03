"""WBGT sources: the Protocol for the future ESP32 station and a dummy source."""

from dataclasses import dataclass
from typing import Protocol

from heatguard_risk.dummy import DummySignal


@dataclass(frozen=True, slots=True)
class WbgtReading:
    wbgt_c: float
    t: float
    """Monotonic time of the measurement."""


class WbgtSource(Protocol):
    source_id: str
    simulated: bool
    """True for dummy sources."""

    def read(self, now: float) -> WbgtReading | None:
        """Latest site WBGT, or None if the station is unavailable."""
        ...


@dataclass(frozen=True, slots=True)
class DummyWbgtConfig:
    base_c: float = 29.0
    amplitude_c: float = 2.0
    period_s: float = 3600.0
    noise_c: float = 0.1
    seed: int = 0


class DummyWbgtSource:
    """Deterministic site WBGT. Never used unless config says ``source = "dummy"``."""

    source_id = "wbgt:dummy"
    simulated = True

    def __init__(self, config: DummyWbgtConfig | None = None) -> None:
        c = config or DummyWbgtConfig()
        self._signal = DummySignal(
            base=c.base_c,
            amplitude=c.amplitude_c,
            period_s=c.period_s,
            noise=c.noise_c,
            seed=c.seed,
        )

    def read(self, now: float) -> WbgtReading:
        return WbgtReading(self._signal.value(now, "site"), now)
