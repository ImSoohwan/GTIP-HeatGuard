"""Colors and value formatting shared by all overlays."""

from heatguard_core import LayerScore, RiskIndex, ScoreStatus, WorkloadLevel
from heatguard_viz.i18n import tr
from heatguard_viz.options import Language
from heatguard_viz.text import Color

WHITE: Color = (255, 255, 255)
BLACK: Color = (0, 0, 0)
GRAY: Color = (170, 170, 170)
TAG: Color = (255, 255, 0)
FALL: Color = (255, 0, 255)
WARN: Color = (80, 80, 255)
DUMMY: Color = (0, 215, 255)
PANEL_BG: Color = (32, 32, 32)

LEVEL_COLORS: dict[WorkloadLevel | None, Color] = {
    WorkloadLevel.LIGHT: (80, 200, 80),
    WorkloadLevel.MODERATE: (0, 190, 255),
    WorkloadLevel.HEAVY: (50, 50, 230),
    None: GRAY,
}


def risk_color(score: float | None) -> Color:
    """Continuous green -> yellow -> red for display only (no alarm thresholds implied)."""
    if score is None:
        return GRAY
    s = max(0.0, min(100.0, score)) / 100.0
    if s < 0.5:
        return (60, 200, int(60 + 380 * s))  # green -> yellow
    return (60, int(200 - 300 * (s - 0.5)), 250)  # yellow -> red


def fmt_hms(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


LAYER_ABBR: dict[str, str] = {
    "workload": "WL",
    "work_time": "WT",
    "skin_temp": "SK",
    "wbgt": "WB",
}
"""Short layer names used next to scores (WL 60, WT 12, SK 40, WB 55)."""


def fmt_score(score: LayerScore | RiskIndex | None, lang: Language) -> str:
    """``"47"``, ``"47*"`` for DUMMY, ``"N/A"`` when unavailable."""
    if score is None or score.score is None:
        return tr(lang, "na")
    star = "*" if score.status is ScoreStatus.DUMMY else ""
    return f"{score.score:.0f}{star}"
