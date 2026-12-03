"""WeightedSumStrict fusion and end-to-end assessment of one worker."""

from datetime import UTC, datetime

import pytest

from heatguard_core import ConfigError, FakeClock, LayerName, LayerScore, ScoreStatus, from_mapping
from heatguard_risk.fusion import FusionConfig, WeightedSumStrict, assess, build_fusion
from heatguard_risk.layers.skin_temp import SkinTempConfig, SkinTempLayer
from heatguard_risk.layers.wbgt import WbgtConfig, WbgtLayer
from heatguard_risk.layers.work_time import WorkTimeLayer
from heatguard_risk.layers.workload import WorkloadLayer

AT = datetime(2026, 12, 3, tzinfo=UTC)
W = "W-001"


def score(layer: LayerName, value: float | None, status: ScoreStatus = ScoreStatus.OK):
    if value is None:
        return LayerScore.unavailable(W, layer, "p", AT, "test")
    return LayerScore(W, layer, value, status, "p", AT)


def all_scores(**overrides) -> dict[LayerName, LayerScore]:
    values = {
        LayerName.WORKLOAD: 60.0,
        LayerName.WORK_TIME: 20.0,
        LayerName.SKIN_TEMP: 40.0,
        LayerName.WBGT: 80.0,
    }
    scores = {layer: score(layer, v) for layer, v in values.items()}
    scores.update({LayerName(k): v for k, v in overrides.items()})
    return scores


def test_equal_weights_average() -> None:
    risk = WeightedSumStrict().combine(W, all_scores(), AT)
    assert (risk.status, risk.score, risk.missing_layers) == (ScoreStatus.OK, 50.0, ())
    assert risk.policy_id.startswith("fusion.weighted_sum_strict@provisional(workload=0.25")


def test_any_unavailable_layer_makes_risk_unavailable() -> None:
    scores = all_scores(wbgt=score(LayerName.WBGT, None))
    del scores[LayerName.SKIN_TEMP]  # missing entirely counts as unavailable too
    risk = WeightedSumStrict().combine(W, scores, AT)
    assert risk.status is ScoreStatus.UNAVAILABLE and risk.score is None
    assert risk.missing_layers == (LayerName.SKIN_TEMP, LayerName.WBGT)


def test_dummy_input_marks_the_result_dummy() -> None:
    scores = all_scores(wbgt=score(LayerName.WBGT, 80.0, ScoreStatus.DUMMY))
    risk = WeightedSumStrict().combine(W, scores, AT)
    assert (risk.status, risk.score) == (ScoreStatus.DUMMY, 50.0)


def test_custom_weights_and_zero_weight_layers_are_ignored() -> None:
    fusion = WeightedSumStrict(
        {LayerName.WORKLOAD: 0.5, LayerName.WBGT: 0.5, LayerName.SKIN_TEMP: 0.0}
    )
    scores = all_scores(skin_temp=score(LayerName.SKIN_TEMP, None))
    risk = fusion.combine(W, scores, AT)
    assert (risk.status, risk.score) == (ScoreStatus.OK, 70.0)


@pytest.mark.parametrize(
    "weights",
    [
        {LayerName.WORKLOAD: 0.5, LayerName.WBGT: 0.4},  # sum 0.9
        {LayerName.WORKLOAD: 1.5, LayerName.WBGT: -0.5},  # out of range
    ],
)
def test_weight_validation(weights) -> None:  # noqa: ANN001
    with pytest.raises(ValueError):
        WeightedSumStrict(weights)


def test_fusion_from_config() -> None:
    cfg = from_mapping(
        FusionConfig,
        {"weights": {"workload": 0.4, "work_time": 0.2, "skin_temp": 0.2, "wbgt": 0.2}},
    )
    assert build_fusion(cfg).combine(W, all_scores(), AT).score == pytest.approx(
        52.0
    )  # 24 + 4 + 8 + 16
    with pytest.raises(ConfigError, match="fusion.weights"):
        build_fusion(FusionConfig(weights={"workload": 1.0, "noise": 0.0}))
    with pytest.raises(ConfigError, match="fusion.policy"):
        build_fusion(FusionConfig(policy="max"))


def test_default_system_is_unavailable_until_sensors_exist() -> None:
    """With dummy sources off (the default) the risk index never shows a number."""
    clock = FakeClock()
    workload = WorkloadLayer(clock=clock)
    layers = [
        workload,
        WorkTimeLayer(levels=workload, clock=clock),
        SkinTempLayer(clock=clock),
        WbgtLayer(clock=clock),
    ]
    result = assess(W, layers, build_fusion(), 0.0, AT)
    assert result.risk.status is ScoreStatus.UNAVAILABLE
    assert set(result.risk.missing_layers) == set(LayerName)
    assert set(result.scores) == set(LayerName)


def test_dummy_sensors_give_a_dummy_risk_once_workers_are_measured() -> None:
    clock = FakeClock()
    skin = SkinTempLayer(SkinTempConfig(source="dummy"), clock=clock)
    wbgt = WbgtLayer(WbgtConfig(source="dummy"), clock=clock)
    skin.update(["W-001", "W-002"], 0.0)
    wbgt.update(0.0)
    fusion = WeightedSumStrict({LayerName.SKIN_TEMP: 0.5, LayerName.WBGT: 0.5})
    result = assess(W, [skin, wbgt], fusion, 0.0, AT)
    assert result.risk.status is ScoreStatus.DUMMY and result.risk.score is not None
