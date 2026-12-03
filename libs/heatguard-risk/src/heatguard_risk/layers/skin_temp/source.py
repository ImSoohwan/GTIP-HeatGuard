"""Skin-temperature sources: the Protocol for the future thermal camera and a dummy source."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from heatguard_core import WorkerId
from heatguard_risk.dummy import DummySignal


class SkinTempSource(Protocol):
    source_id: str
    simulated: bool
    """True for dummy sources."""

    def read(self, worker_ids: Sequence[WorkerId], now: float) -> Mapping[WorkerId, float] | None:
        """Skin temperature (deg C) of those ``worker_ids`` that could be measured at ``now``.

        None if the source itself is unavailable (disconnected, no frame).
        """
        ...


@dataclass(frozen=True, slots=True)
class DummySkinTempConfig:
    base_c: float = 34.0
    amplitude_c: float = 0.4
    period_s: float = 900.0
    noise_c: float = 0.05
    spread_c: float = 0.8
    """Each worker gets a constant offset within +-spread_c, so deviations differ."""
    seed: int = 0


class DummySkinTempSource:
    """Deterministic per-worker values. Never used unless config says ``source = "dummy"``."""

    source_id = "skin_temp:dummy"
    simulated = True

    def __init__(self, config: DummySkinTempConfig | None = None) -> None:
        c = config or DummySkinTempConfig()
        self._signal = DummySignal(
            base=c.base_c,
            amplitude=c.amplitude_c,
            period_s=c.period_s,
            noise=c.noise_c,
            spread=c.spread_c,
            seed=c.seed,
        )

    def read(self, worker_ids: Sequence[WorkerId], now: float) -> dict[WorkerId, float]:
        return {w: self._signal.value(now, w) for w in worker_ids}
