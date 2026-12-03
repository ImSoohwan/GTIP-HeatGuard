"""Layer (3) skin-temperature deviation: a worker's skin temperature relative to the others.

The thermal camera (FLIR Lepton 3.5) is not integrated yet; only ``source = "none"`` (the layer
is UNAVAILABLE) and ``source = "dummy"`` exist. The relative deviation needs a comparison group:
with fewer than ``min_workers`` measured workers the score is UNAVAILABLE.
"""

import threading
from collections.abc import Sequence
from dataclasses import dataclass, field

from heatguard_core import (
    Clock,
    LayerName,
    LayerScore,
    ScoreStatus,
    SourceHealth,
    SystemClock,
    WorkerId,
)
from heatguard_risk.layers.skin_temp.scoring import DummyDeviationRamp
from heatguard_risk.layers.skin_temp.source import (
    DummySkinTempConfig,
    DummySkinTempSource,
    SkinTempSource,
)
from heatguard_risk.scoring import DUMMY, ScoringPolicy
from heatguard_risk.sources import DUMMY_VERSION, SourceKind, SourceStatus


@dataclass(frozen=True, slots=True)
class SkinTempConfig:
    source: SourceKind = "none"
    stale_s: float = 10.0
    """A reading older than this is not used."""
    min_workers: int = 2
    """Workers measured at the same time needed for a relative deviation."""
    dummy: DummySkinTempConfig = field(default_factory=DummySkinTempConfig)

    def __post_init__(self) -> None:
        if self.stale_s <= 0 or self.min_workers < 2:
            raise ValueError("stale_s must be positive and min_workers at least 2")


def build_skin_temp_source(config: SkinTempConfig) -> SkinTempSource | None:
    if config.source == "dummy":
        return DummySkinTempSource(config.dummy)
    return None


@dataclass(frozen=True, slots=True)
class SkinTempReading:
    worker_id: WorkerId
    temp_c: float
    deviation_c: float | None
    """Temperature minus the mean of the other workers measured at the same time."""
    t: float


class SkinTempLayer:
    name = LayerName.SKIN_TEMP

    def __init__(
        self,
        config: SkinTempConfig | None = None,
        source: SkinTempSource | None = None,
        policy: ScoringPolicy[float] | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.config = config or SkinTempConfig()
        self.source = source if source is not None else build_skin_temp_source(self.config)
        self.policy: ScoringPolicy[float] = policy or DummyDeviationRamp()
        self._clock = clock or SystemClock()
        self._lock = threading.Lock()
        self._latest: dict[WorkerId, SkinTempReading] = {}
        self._status = (
            None
            if self.source is None
            else SourceStatus(
                self.source.source_id,
                self.source.simulated,
                DUMMY_VERSION if self.source.simulated else "",
            )
        )

    def update(self, worker_ids: Sequence[WorkerId], now: float) -> None:
        """Measure the workers currently visible (called periodically by the pipeline)."""
        if self.source is None or self._status is None or not worker_ids:
            return
        temps = self.source.read(worker_ids, now)
        with self._lock:
            if temps is None:
                self._status.failed("no data from source")
                return
            self._status.ok(now)
            enough = len(temps) >= self.config.min_workers
            for worker_id, temp in temps.items():
                deviation = None
                if enough:
                    others = [v for w, v in temps.items() if w != worker_id]
                    deviation = temp - sum(others) / len(others)
                self._latest[worker_id] = SkinTempReading(worker_id, temp, deviation, now)

    def reading(self, worker_id: WorkerId, now: float) -> SkinTempReading | None:
        """Latest reading if not older than ``stale_s``."""
        with self._lock:
            r = self._latest.get(worker_id)
        return r if r is not None and now - r.t <= self.config.stale_s else None

    def score(self, worker_id: WorkerId, now: float) -> LayerScore:
        observed_at = self._clock.to_utc(now)

        def unavailable(reason: str) -> LayerScore:
            return LayerScore.unavailable(
                worker_id, self.name, self.policy.policy_id, observed_at, reason
            )

        if self.source is None:
            return unavailable("no skin-temperature source")
        r = self.reading(worker_id, now)
        if r is None:
            return unavailable("not measured recently")
        if r.deviation_c is None:
            return unavailable(f"fewer than {self.config.min_workers} workers measured")
        simulated = self.source.simulated or self.policy.basis == DUMMY
        return LayerScore(
            worker_id=worker_id,
            layer=self.name,
            score=self.policy.score(r.deviation_c),
            status=ScoreStatus.DUMMY if simulated else ScoreStatus.OK,
            policy_id=self.policy.policy_id,
            observed_at=observed_at,
        )

    def health(self, now: float) -> SourceHealth | None:
        """None when no source is configured."""
        with self._lock:
            if self._status is None:
                return None
            return self._status.health(now, self.config.stale_s, self._clock)
