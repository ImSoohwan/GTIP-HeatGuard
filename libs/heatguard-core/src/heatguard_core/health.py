"""Source health, field-compatible with ``wbgt_pilot.source_health.SourceHealth``.

The only addition is ``simulated``: True for dummy sources, so the dashboard can tell them
apart from real sensors. It defaults to False and comes last, so existing readers still work.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

type HealthState = Literal["connecting", "live", "stale", "stopped"]


@dataclass(frozen=True, slots=True)
class SourceHealth:
    source_id: str
    state: HealthState
    updated_at: datetime
    last_frame_at: datetime | None
    reconnect_attempts: int
    model_version: str
    model_checksum: str
    last_error: str | None = None
    simulated: bool = False

    def effective_state(self, now: datetime, stale_after: timedelta) -> HealthState:
        if self.state == "live" and (
            self.last_frame_at is None or now - self.last_frame_at > stale_after
        ):
            return "stale"
        return self.state
