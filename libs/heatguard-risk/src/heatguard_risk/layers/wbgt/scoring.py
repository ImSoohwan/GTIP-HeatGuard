"""Site WBGT (deg C) -> score."""

from dataclasses import dataclass

from heatguard_risk.scoring import DUMMY, make_policy_id, ramp_score


@dataclass(frozen=True, slots=True)
class DummyWbgtRamp:
    """Placeholder until the WBGT scoring is agreed (e.g. against ISO 7243 reference values
    per workload): linear from ``zero_at_c`` (0) to ``full_at_c`` (100). Status DUMMY."""

    zero_at_c: float = 25.0
    full_at_c: float = 33.0

    def __post_init__(self) -> None:
        if self.full_at_c <= self.zero_at_c:
            raise ValueError("need zero_at_c < full_at_c")

    @property
    def basis(self) -> str:
        return DUMMY

    @property
    def policy_id(self) -> str:
        params = {"zero_at_c": self.zero_at_c, "full_at_c": self.full_at_c}
        return make_policy_id("wbgt", "dummy_ramp", self.basis, params)

    def score(self, value: float, /) -> float:
        return ramp_score(value, self.zero_at_c, self.full_at_c)
