from datetime import UTC, datetime

import pytest

from heatguard_core import LayerName, LayerScore, RiskIndex, ScoreStatus, WorkloadLevel

T = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def score(value: float | None, status: ScoreStatus) -> LayerScore:
    return LayerScore("W-001", LayerName.WORKLOAD, value, status, "test@v1", T)


def test_valid_scores() -> None:
    assert score(0, ScoreStatus.OK).available
    assert score(100, ScoreStatus.DUMMY).available
    assert not score(None, ScoreStatus.UNAVAILABLE).available


@pytest.mark.parametrize(
    ("value", "status"),
    [
        (None, ScoreStatus.OK),
        (50, ScoreStatus.UNAVAILABLE),
        (-0.1, ScoreStatus.OK),
        (100.1, ScoreStatus.DUMMY),
        (float("nan"), ScoreStatus.OK),
    ],
)
def test_invalid_scores(value: float | None, status: ScoreStatus) -> None:
    with pytest.raises(ValueError):
        score(value, status)


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValueError):
        LayerScore("W-001", LayerName.WBGT, 10, ScoreStatus.OK, "p", datetime(2026, 1, 1))


def test_unavailable_factory_keeps_reason() -> None:
    s = LayerScore.unavailable("W-001", LayerName.SKIN_TEMP, "p", T, "fewer than 2 workers")
    assert s.score is None and s.status is ScoreStatus.UNAVAILABLE
    assert s.reason == "fewer than 2 workers"


def test_risk_index_validation() -> None:
    risk = RiskIndex("W-001", None, ScoreStatus.UNAVAILABLE, "fusion@v1", T, (LayerName.WBGT,))
    assert risk.missing_layers == (LayerName.WBGT,)
    with pytest.raises(ValueError):
        RiskIndex("W-001", None, ScoreStatus.OK, "fusion@v1", T)


def test_enum_values_match_the_dashboard_contract() -> None:
    assert [m.value for m in LayerName] == ["workload", "work_time", "skin_temp", "wbgt"]
    assert [m.value for m in WorkloadLevel] == ["light", "moderate", "heavy"]
