"""Accumulated work seconds -> score."""

from dataclasses import dataclass

from heatguard_risk.scoring import PROVISIONAL, make_policy_id, ramp_score


@dataclass(frozen=True, slots=True)
class LinearRamp:
    """0 at ``zero_at_s``, 100 at ``full_at_s``, linear in between, clamped outside.

    Provisional values agreed on 2026-12-03: 0 s -> 0, 2 h -> 100.
    """

    zero_at_s: float = 0.0
    full_at_s: float = 7200.0

    def __post_init__(self) -> None:
        if self.zero_at_s < 0 or self.full_at_s <= self.zero_at_s:
            raise ValueError("need 0 <= zero_at_s < full_at_s")

    @property
    def basis(self) -> str:
        return PROVISIONAL

    @property
    def policy_id(self) -> str:
        params = {"zero_at_s": self.zero_at_s, "full_at_s": self.full_at_s}
        return make_policy_id("work_time", "linear_ramp", self.basis, params)

    def score(self, value: float, /) -> float:
        return ramp_score(value, self.zero_at_s, self.full_at_s)
