"""Shared bookkeeping for sensor sources (WBGT station, thermal camera): health reporting."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from heatguard_core import Clock, HealthState, SourceHealth

type SourceKind = Literal["none", "dummy"]
"""``"none"``: the layer is UNAVAILABLE. ``"dummy"``: deterministic dummy values (status DUMMY).
Real sources ("esp32", "lepton") are added here when the hardware exists."""

DUMMY_VERSION = "dummy"


@dataclass(slots=True)
class SourceStatus:
    """Mutable read status of one source; turned into a :class:`SourceHealth` on request."""

    source_id: str
    simulated: bool
    model_version: str = ""
    last_read_t: float | None = None
    last_error: str | None = None
    failures: int = 0

    def ok(self, t: float) -> None:
        self.last_read_t, self.last_error = t, None

    def failed(self, error: str) -> None:
        self.last_error = error
        self.failures += 1

    def health(self, now: float, stale_s: float, clock: Clock) -> SourceHealth:
        state: HealthState
        if self.last_read_t is None:
            state = "connecting"
        elif now - self.last_read_t > stale_s:
            state = "stale"
        else:
            state = "live"
        last: datetime | None = None if self.last_read_t is None else clock.to_utc(self.last_read_t)
        return SourceHealth(
            source_id=self.source_id,
            state=state,
            updated_at=clock.to_utc(now),
            last_frame_at=last,
            reconnect_attempts=self.failures,
            model_version=self.model_version,
            model_checksum="",
            last_error=self.last_error,
            simulated=self.simulated,
        )
