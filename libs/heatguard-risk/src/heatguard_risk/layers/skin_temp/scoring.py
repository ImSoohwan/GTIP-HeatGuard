"""Skin-temperature deviation (deg C above the other workers) -> score."""

from dataclasses import dataclass

from heatguard_risk.scoring import DUMMY, make_policy_id, ramp_score


@dataclass(frozen=True, slots=True)
class DummyDeviationRamp:
    """Placeholder until the thermal-camera layer is designed: linear from ``zero_at_c`` (0) to
    ``full_at_c`` (100). Its scores are always status DUMMY."""

    zero_at_c: float = -1.0
    full_at_c: float = 2.0

    def __post_init__(self) -> None:
        if self.full_at_c <= self.zero_at_c:
            raise ValueError("need zero_at_c < full_at_c")

    @property
    def basis(self) -> str:
        return DUMMY

    @property
    def policy_id(self) -> str:
        params = {"zero_at_c": self.zero_at_c, "full_at_c": self.full_at_c}
        return make_policy_id("skin_temp", "dummy_ramp", self.basis, params)

    def score(self, value: float, /) -> float:
        return ramp_score(value, self.zero_at_c, self.full_at_c)
