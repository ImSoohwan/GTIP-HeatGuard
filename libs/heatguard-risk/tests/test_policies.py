"""Scoring policies, the registry and config selection."""

import pytest

from heatguard_core import ConfigError, LayerName, WorkloadLevel, from_mapping
from heatguard_risk.layers.work_time import LinearRamp
from heatguard_risk.layers.workload import LevelTable
from heatguard_risk.policies import build_policy
from heatguard_risk.scoring import PolicySpec


def test_level_table_provisional_values() -> None:
    p = LevelTable()
    assert [p.score(lv) for lv in WorkloadLevel] == [30.0, 60.0, 90.0]
    assert p.basis == "provisional"
    with pytest.raises(ValueError):
        LevelTable(heavy=120)


@pytest.mark.parametrize(
    ("seconds", "score"),
    [(-5, 0.0), (0, 0.0), (1800, 25.0), (3600, 50.0), (7200, 100.0), (10_000, 100.0)],
)
def test_linear_ramp_is_clamped(seconds: float, score: float) -> None:
    assert LinearRamp().score(seconds) == pytest.approx(score)


def test_linear_ramp_validation() -> None:
    with pytest.raises(ValueError):
        LinearRamp(zero_at_s=100, full_at_s=100)


def test_policy_id_reflects_parameters() -> None:
    assert LevelTable().policy_id != LevelTable(heavy=95).policy_id
    assert "heavy=95" in LevelTable(heavy=95).policy_id


def test_build_policy_defaults_and_params() -> None:
    assert isinstance(build_policy(LayerName.WORKLOAD), LevelTable)
    p = build_policy(LayerName.WORK_TIME, PolicySpec("linear_ramp", {"full_at_s": 3600}))
    assert p.score(1800) == pytest.approx(50.0)


@pytest.mark.parametrize(
    ("layer", "spec", "message"),
    [
        (LayerName.WORKLOAD, PolicySpec("nope"), "unknown 'nope'"),
        (LayerName.WORKLOAD, PolicySpec("level_table", {"extreme": 99}), "params"),
        (LayerName.WORK_TIME, PolicySpec("linear_ramp", {"full_at_s": -1}), "params"),
    ],
)
def test_build_policy_errors(layer: LayerName, spec: PolicySpec, message: str) -> None:
    with pytest.raises(ConfigError, match=message):
        build_policy(layer, spec)


def test_policy_spec_from_config() -> None:
    spec = from_mapping(PolicySpec, {"policy": "linear_ramp", "params": {"full_at_s": 3600}})
    assert build_policy(LayerName.WORK_TIME, spec).score(3600) == 100.0
