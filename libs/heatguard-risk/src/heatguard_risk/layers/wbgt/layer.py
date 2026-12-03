"""Layer (4) WBGT: one site-wide value, applied to every worker.

The ESP32 station (SHT3x, DS18B20 globe, SEN0170 wind) is not integrated yet; only
``source = "none"`` (the layer is UNAVAILABLE) and ``source = "dummy"`` exist. Later the value
may come from the dashboard API (``POST /sensors/env-telemetry``) through a new source class.
"""

import threading
from dataclasses import dataclass, field

from heatguard_core import (
    Clock,
    LayerName,
    LayerScore,
    ScoreStatus,
    SiteState,
    SourceHealth,
    SystemClock,
    WorkerId,
)
from heatguard_risk.layers.wbgt.scoring import DummyWbgtRamp
from heatguard_risk.layers.wbgt.source import (
    DummyWbgtConfig,
    DummyWbgtSource,
    WbgtReading,
    WbgtSource,
)
from heatguard_risk.scoring import DUMMY, ScoringPolicy
from heatguard_risk.sources import DUMMY_VERSION, SourceKind, SourceStatus


@dataclass(frozen=True, slots=True)
class WbgtConfig:
    source: SourceKind = "none"
    stale_s: float = 120.0
    """A reading older than this is not used."""
    dummy: DummyWbgtConfig = field(default_factory=DummyWbgtConfig)

    def __post_init__(self) -> None:
        if self.stale_s <= 0:
            raise ValueError("stale_s must be positive")


def build_wbgt_source(config: WbgtConfig) -> WbgtSource | None:
    if config.source == "dummy":
        return DummyWbgtSource(config.dummy)
    return None


class WbgtLayer:
    name = LayerName.WBGT

    def __init__(
        self,
        config: WbgtConfig | None = None,
        source: WbgtSource | None = None,
        policy: ScoringPolicy[float] | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.config = config or WbgtConfig()
        self.source = source if source is not None else build_wbgt_source(self.config)
        self.policy: ScoringPolicy[float] = policy or DummyWbgtRamp()
        self._clock = clock or SystemClock()
        self._lock = threading.Lock()
        self._latest: WbgtReading | None = None
        self._status = (
            None
            if self.source is None
            else SourceStatus(
                self.source.source_id,
                self.source.simulated,
                DUMMY_VERSION if self.source.simulated else "",
            )
        )

    @property
    def _simulated(self) -> bool:
        return self.source is not None and (self.source.simulated or self.policy.basis == DUMMY)

    def update(self, now: float) -> None:
        """Poll the source (called periodically by the pipeline)."""
        if self.source is None or self._status is None:
            return
        reading = self.source.read(now)
        with self._lock:
            if reading is None:
                self._status.failed("no data from source")
                return
            self._status.ok(reading.t)
            self._latest = reading

    def reading(self, now: float) -> WbgtReading | None:
        """Latest reading if not older than ``stale_s``."""
        with self._lock:
            r = self._latest
        return r if r is not None and now - r.t <= self.config.stale_s else None

    def site(self, now: float) -> SiteState:
        r = self.reading(now)
        if r is None:
            return SiteState()
        return SiteState(r.wbgt_c, ScoreStatus.DUMMY if self._simulated else ScoreStatus.OK)

    def score(self, worker_id: WorkerId, now: float) -> LayerScore:
        observed_at = self._clock.to_utc(now)
        if self.source is None:
            reason = "no WBGT source"
        elif (r := self.reading(now)) is None:
            reason = "no recent WBGT reading"
        else:
            return LayerScore(
                worker_id=worker_id,
                layer=self.name,
                score=self.policy.score(r.wbgt_c),
                status=ScoreStatus.DUMMY if self._simulated else ScoreStatus.OK,
                policy_id=self.policy.policy_id,
                observed_at=observed_at,
            )
        return LayerScore.unavailable(
            worker_id, self.name, self.policy.policy_id, observed_at, reason
        )

    def health(self, now: float) -> SourceHealth | None:
        """None when no source is configured."""
        with self._lock:
            if self._status is None:
                return None
            return self._status.health(now, self.config.stale_s, self._clock)
