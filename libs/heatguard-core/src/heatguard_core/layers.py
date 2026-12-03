"""Pre-detection layer scores and the fused heat-risk index.

Every score carries a :class:`ScoreStatus` and the ``policy_id`` of the rule that produced it,
so provisional or dummy numbers can never be mistaken for real measurements.
"""

import math
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from heatguard_core.types import WorkerId

SCORE_MIN = 0.0
SCORE_MAX = 100.0


class LayerName(StrEnum):
    WORKLOAD = "workload"
    WORK_TIME = "work_time"
    SKIN_TEMP = "skin_temp"
    WBGT = "wbgt"


class ScoreStatus(StrEnum):
    OK = "ok"
    DUMMY = "dummy"
    """Produced from a dummy source or dummy policy; never a real measurement."""
    UNAVAILABLE = "unavailable"
    """No data, stale data, or a disconnected source. The score is ``None``."""


def _check_score(score: float | None, status: ScoreStatus) -> None:
    if status is ScoreStatus.UNAVAILABLE:
        if score is not None:
            raise ValueError("an UNAVAILABLE score must be None")
        return
    if score is None:
        raise ValueError(f"a {status} score needs a value")
    if math.isnan(score) or not SCORE_MIN <= score <= SCORE_MAX:
        raise ValueError(f"score must be within [{SCORE_MIN}, {SCORE_MAX}], got {score}")


def _check_utc(observed_at: datetime) -> None:
    if observed_at.tzinfo is None or observed_at.utcoffset() is None:
        raise ValueError("observed_at must be timezone-aware")


@dataclass(frozen=True, slots=True)
class LayerScore:
    """Score (0-100) of one layer for one worker at one moment."""

    worker_id: WorkerId
    layer: LayerName
    score: float | None
    status: ScoreStatus
    policy_id: str
    observed_at: datetime
    reason: str | None = None
    """Why the score is UNAVAILABLE (or other short context), for logs and the dashboard."""

    def __post_init__(self) -> None:
        _check_score(self.score, self.status)
        _check_utc(self.observed_at)

    @property
    def available(self) -> bool:
        return self.status is not ScoreStatus.UNAVAILABLE

    @classmethod
    def unavailable(
        cls,
        worker_id: WorkerId,
        layer: LayerName,
        policy_id: str,
        observed_at: datetime,
        reason: str,
    ) -> "LayerScore":
        return cls(
            worker_id=worker_id,
            layer=layer,
            score=None,
            status=ScoreStatus.UNAVAILABLE,
            policy_id=policy_id,
            observed_at=observed_at,
            reason=reason,
        )


@dataclass(frozen=True, slots=True)
class RiskIndex:
    """Fused heat-risk index (0-100) of one worker.

    ``status`` is DUMMY when any input layer was DUMMY, and UNAVAILABLE (``score is None``)
    when the fusion policy could not produce a value; ``missing_layers`` lists the cause.
    """

    worker_id: WorkerId
    score: float | None
    status: ScoreStatus
    policy_id: str
    observed_at: datetime
    missing_layers: tuple[LayerName, ...] = ()

    def __post_init__(self) -> None:
        _check_score(self.score, self.status)
        _check_utc(self.observed_at)
