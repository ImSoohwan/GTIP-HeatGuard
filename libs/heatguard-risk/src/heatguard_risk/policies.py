"""Registry of scoring policies selectable from config.

To add an evidence-based rule: write the policy class next to the layer (with tests and a
``basis`` reference), add one line here, and select it in ``config/heatguard.toml``::

    [scoring.workload]
    policy = "level_table"
    params = { light = 30, moderate = 60, heavy = 90 }
"""

from typing import Any

from heatguard_core import ConfigError, LayerName
from heatguard_risk.layers.work_time.scoring import LinearRamp
from heatguard_risk.layers.workload.scoring import LevelTable
from heatguard_risk.scoring import PolicySpec, ScoringPolicy

POLICIES: dict[LayerName, dict[str, type]] = {
    LayerName.WORKLOAD: {"level_table": LevelTable},
    LayerName.WORK_TIME: {"linear_ramp": LinearRamp},
}

DEFAULT_POLICIES: dict[LayerName, PolicySpec] = {
    LayerName.WORKLOAD: PolicySpec("level_table"),
    LayerName.WORK_TIME: PolicySpec("linear_ramp"),
}


def build_policy(layer: LayerName, spec: PolicySpec | None = None) -> ScoringPolicy[Any]:
    """Instantiate the policy named in ``spec`` (default policy of the layer if None)."""
    spec = spec or DEFAULT_POLICIES.get(layer)
    where = f"scoring.{layer}"
    if spec is None:
        raise ConfigError(f"{where}: no default policy; choose one")
    available = POLICIES.get(layer, {})
    cls = available.get(spec.policy)
    if cls is None:
        raise ConfigError(f"{where}.policy: unknown {spec.policy!r}; one of {sorted(available)}")
    try:
        return cls(**spec.params)
    except (TypeError, ValueError) as e:
        raise ConfigError(f"{where}.params: {e}") from e
