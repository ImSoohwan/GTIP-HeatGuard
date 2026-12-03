"""Scoring policies: how a layer turns its raw state into a 0-100 score.

No layer hard-codes its score formula. A layer computes a typed raw value (a workload level,
seconds of work, a temperature deviation, ...) and asks its :class:`ScoringPolicy` for the
score. Replacing a provisional rule with an evidence-based one means adding a policy class with
its own tests and ``basis`` reference, registering it in :mod:`heatguard_risk.policies`, and
changing one line of config. Layers, fusion, visualization and the dashboard contract stay the
same.

Every score carries the ``policy_id`` of the rule that produced it.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Protocol

from heatguard_core.layers import SCORE_MAX, SCORE_MIN

PROVISIONAL = "provisional"
"""``basis`` of a temporary rule agreed by the team without a cited reference."""
DUMMY = "dummy"
"""``basis`` of a placeholder rule for a layer without hardware; its scores are status DUMMY."""


class ScoringPolicy[InputT](Protocol):
    @property
    def policy_id(self) -> str:
        """Unique, human-readable identity of the rule including its parameters."""
        ...

    @property
    def basis(self) -> str:
        """``"provisional"`` or a reference (standard, paper, team decision)."""
        ...

    def score(self, value: InputT, /) -> float:
        """Score in [0, 100]."""
        ...


@dataclass(frozen=True, slots=True)
class PolicySpec:
    """Policy selection in config, e.g. ``{ policy = "linear_ramp", params = { ... } }``."""

    policy: str
    params: dict[str, float] = field(default_factory=dict)


def make_policy_id(layer: str, name: str, basis: str, params: Mapping[str, float]) -> str:
    """``workload.level_table@provisional(light=30,moderate=60,heavy=90)``."""
    args = ",".join(f"{k}={_fmt(v)}" for k, v in params.items())
    return f"{layer}.{name}@{basis}({args})"


def clamp_score(value: float) -> float:
    return min(SCORE_MAX, max(SCORE_MIN, value))


def ramp_score(value: float, zero_at: float, full_at: float) -> float:
    """0 at ``zero_at``, 100 at ``full_at``, linear in between, clamped outside."""
    if full_at <= zero_at:
        raise ValueError("need zero_at < full_at")
    return clamp_score((value - zero_at) / (full_at - zero_at) * 100.0)


def check_score_param(name: str, value: float) -> None:
    if not SCORE_MIN <= value <= SCORE_MAX:
        raise ValueError(f"{name} must be within [{SCORE_MIN:g}, {SCORE_MAX:g}], got {value}")


def _fmt(value: float) -> str:
    return f"{value:g}"
