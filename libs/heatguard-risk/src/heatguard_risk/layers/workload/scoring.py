"""Workload level -> score."""

from dataclasses import dataclass

from heatguard_core import WorkloadLevel
from heatguard_risk.scoring import PROVISIONAL, check_score_param, make_policy_id


@dataclass(frozen=True, slots=True)
class LevelTable:
    """Fixed score per level. Provisional values agreed on 2026-12-03 (30 / 60 / 90)."""

    light: float = 30.0
    moderate: float = 60.0
    heavy: float = 90.0

    def __post_init__(self) -> None:
        for name in ("light", "moderate", "heavy"):
            check_score_param(name, getattr(self, name))

    @property
    def basis(self) -> str:
        return PROVISIONAL

    @property
    def policy_id(self) -> str:
        params = {"light": self.light, "moderate": self.moderate, "heavy": self.heavy}
        return make_policy_id("workload", "level_table", self.basis, params)

    def score(self, value: WorkloadLevel, /) -> float:
        return {
            WorkloadLevel.LIGHT: self.light,
            WorkloadLevel.MODERATE: self.moderate,
            WorkloadLevel.HEAVY: self.heavy,
        }[value]
