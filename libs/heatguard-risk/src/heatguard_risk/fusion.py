"""Fusion of the layer scores into one heat-risk index per worker (0-100).

Current policy, :class:`WeightedSumStrict` (team decision 2026-12-03, to be revisited):

* ``risk = sum(w_i * score_i)`` with ``w_i`` in [0, 1] and ``sum(w_i) = 1``
* provisional weights: 0.25 for each of the four layers
* any weighted layer UNAVAILABLE (or missing) -> the risk index is UNAVAILABLE and lists the
  missing layers; nothing is guessed or renormalized
* any input DUMMY -> the risk index is computed but its status is DUMMY

Open questions (weight renormalization when a layer is missing, an override floor such as
"any layer >= 90 sets a minimum") fit as new :class:`FusionPolicy` classes.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from heatguard_core import ConfigError, LayerName, LayerScore, RiskIndex, ScoreStatus, WorkerId
from heatguard_risk.layers.base import Layer
from heatguard_risk.scoring import PROVISIONAL, clamp_score, make_policy_id

EQUAL_WEIGHTS: dict[LayerName, float] = dict.fromkeys(LayerName, 0.25)


class FusionPolicy(Protocol):
    @property
    def policy_id(self) -> str: ...

    def combine(
        self, worker_id: WorkerId, scores: Mapping[LayerName, LayerScore], observed_at: datetime
    ) -> RiskIndex: ...


@dataclass(frozen=True, slots=True)
class WeightedSumStrict:
    weights: Mapping[LayerName, float] = field(default_factory=lambda: dict(EQUAL_WEIGHTS))
    """Layers with weight 0 are ignored (neither required nor counted)."""

    def __post_init__(self) -> None:
        for layer, w in self.weights.items():
            if not isinstance(layer, LayerName):
                raise ValueError(f"unknown layer {layer!r}")
            if not 0.0 <= w <= 1.0:
                raise ValueError(f"weight of {layer} must be within [0, 1], got {w}")
        total = sum(self.weights.values())
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"weights must sum to 1, got {total:g}")

    @property
    def basis(self) -> str:
        return PROVISIONAL

    @property
    def policy_id(self) -> str:
        params = {str(layer): w for layer, w in self.weights.items()}
        return make_policy_id("fusion", "weighted_sum_strict", self.basis, params)

    def combine(
        self, worker_id: WorkerId, scores: Mapping[LayerName, LayerScore], observed_at: datetime
    ) -> RiskIndex:
        used = [(layer, w) for layer, w in self.weights.items() if w > 0]
        missing = tuple(
            layer for layer, _ in used if layer not in scores or not scores[layer].available
        )
        if missing:
            return RiskIndex(
                worker_id, None, ScoreStatus.UNAVAILABLE, self.policy_id, observed_at, missing
            )
        total = 0.0
        for layer, w in used:
            score = scores[layer].score
            assert score is not None  # available scores always have a value
            total += w * score
        dummy = any(scores[layer].status is ScoreStatus.DUMMY for layer, _ in used)
        status = ScoreStatus.DUMMY if dummy else ScoreStatus.OK
        return RiskIndex(worker_id, clamp_score(total), status, self.policy_id, observed_at)


@dataclass(frozen=True, slots=True)
class FusionConfig:
    policy: str = "weighted_sum_strict"
    weights: dict[str, float] = field(
        default_factory=lambda: {str(k): v for k, v in EQUAL_WEIGHTS.items()}
    )


def build_fusion(config: FusionConfig | None = None) -> FusionPolicy:
    config = config or FusionConfig()
    if config.policy != "weighted_sum_strict":
        raise ConfigError(
            f"fusion.policy: unknown {config.policy!r}; one of ['weighted_sum_strict']"
        )
    try:
        weights = {LayerName(k): v for k, v in config.weights.items()}
        return WeightedSumStrict(weights)
    except ValueError as e:
        raise ConfigError(f"fusion.weights: {e}") from e


@dataclass(frozen=True, slots=True)
class WorkerAssessment:
    """All layer scores of one worker and the fused risk index."""

    worker_id: WorkerId
    scores: Mapping[LayerName, LayerScore]
    risk: RiskIndex


def assess(
    worker_id: WorkerId,
    layers: Sequence[Layer],
    fusion: FusionPolicy,
    now: float,
    observed_at: datetime,
) -> WorkerAssessment:
    """Score one worker on every layer and fuse the scores."""
    scores = {layer.name: layer.score(worker_id, now) for layer in layers}
    return WorkerAssessment(worker_id, scores, fusion.combine(worker_id, scores, observed_at))
