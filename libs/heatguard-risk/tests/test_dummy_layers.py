"""Skin-temperature and WBGT layers with dummy / missing sources."""

import pytest

from heatguard_core import FakeClock, LayerName, ScoreStatus, WorkerId
from heatguard_risk.dummy import DummySignal
from heatguard_risk.layers.skin_temp import (
    DummyDeviationRamp,
    DummySkinTempConfig,
    SkinTempConfig,
    SkinTempLayer,
)
from heatguard_risk.layers.wbgt import DummyWbgtRamp, WbgtConfig, WbgtLayer, WbgtReading

WORKERS = ["W-001", "W-002", "W-003"]

# --------------------------------------------------------------------------- dummy signal


def test_dummy_signal_is_reproducible_and_differs_per_key() -> None:
    s = DummySignal(base=34, amplitude=0.4, period_s=900, noise=0.05, spread=0.8, seed=1)
    assert s.value(12.3, "W-001") == DummySignal(34, 0.4, 900, 0.05, 0.8, 1).value(12.3, "W-001")
    assert s.value(12.3, "W-001") != s.value(12.3, "W-002")
    assert s.value(12.3, "W-001") != DummySignal(34, 0.4, 900, 0.05, 0.8, 2).value(12.3, "W-001")
    values = [s.value(t, "W-001") for t in range(0, 3600, 10)]
    assert 34 - 1.5 < min(values) and max(values) < 34 + 1.5


def test_dummy_signal_without_variation_is_constant() -> None:
    s = DummySignal(base=29.0)
    assert {s.value(t, k) for t in (0, 100, 5000) for k in ("", "a")} == {29.0}
    with pytest.raises(ValueError):
        DummySignal(base=1, period_s=0)


# --------------------------------------------------------------------------- skin temp


def test_skin_temp_without_source_is_unavailable() -> None:
    layer = SkinTempLayer(clock=FakeClock())
    layer.update(WORKERS, 0.0)
    s = layer.score("W-001", 0.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.reason == "no skin-temperature source"
    assert s.layer is LayerName.SKIN_TEMP and layer.health(0.0) is None


def dummy_skin(**kw) -> SkinTempLayer:
    return SkinTempLayer(SkinTempConfig(source="dummy", **kw), clock=FakeClock())


def test_dummy_skin_temp_scores_are_dummy_and_relative() -> None:
    layer = dummy_skin()
    layer.update(WORKERS, 5.0)
    readings = [layer.reading(w, 5.0) for w in WORKERS]
    assert all(r is not None and r.deviation_c is not None for r in readings)
    assert sum(r.deviation_c for r in readings) == pytest.approx(0.0, abs=1e-9)  # type: ignore[union-attr]
    s = layer.score("W-001", 5.0)
    assert s.status is ScoreStatus.DUMMY and s.score is not None
    assert s.policy_id.startswith("skin_temp.dummy_ramp@dummy")
    health = layer.health(5.0)
    assert health is not None and health.simulated and health.state == "live"


def test_skin_temp_needs_a_comparison_group() -> None:
    layer = dummy_skin()
    layer.update(["W-001"], 0.0)
    s = layer.score("W-001", 0.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.reason == "fewer than 2 workers measured"


def test_dummy_solo_baseline_scores_one_worker() -> None:
    layer = dummy_skin(dummy_solo_baseline_c=34.0)
    layer.update(["W-001"], 0.0)
    r = layer.reading("W-001", 0.0)
    assert r is not None and r.vs_baseline and r.deviation_c == pytest.approx(r.temp_c - 34.0)
    s = layer.score("W-001", 0.0)
    assert s.status is ScoreStatus.DUMMY and s.score is not None and "baseline" in (s.reason or "")
    # with a comparison group the baseline is not used
    layer.update(WORKERS, 1.0)
    r2 = layer.reading("W-001", 1.0)
    assert r2 is not None and not r2.vs_baseline and layer.score("W-001", 1.0).reason is None


def test_solo_baseline_is_rejected_for_real_sources() -> None:
    with pytest.raises(ValueError, match="dummy"):
        SkinTempConfig(source="none", dummy_solo_baseline_c=34.0)
    # an injected real source ignores the baseline even if configured
    config = SkinTempConfig(source="dummy", dummy_solo_baseline_c=34.0)
    layer = SkinTempLayer(config, source=FixedSkinSource({"W-001": 35.0}), clock=FakeClock())
    layer.update(["W-001"], 0.0)
    assert layer.score("W-001", 0.0).status is ScoreStatus.UNAVAILABLE


def test_skin_temp_reading_goes_stale() -> None:
    layer = dummy_skin(stale_s=10.0)
    layer.update(WORKERS, 0.0)
    assert layer.score("W-002", 10.0).status is ScoreStatus.DUMMY
    stale = layer.score("W-002", 10.5)
    assert stale.status is ScoreStatus.UNAVAILABLE and stale.reason == "not measured recently"
    assert layer.health(10.5).state == "stale"  # type: ignore[union-attr]


class BrokenSkinSource:
    source_id = "skin_temp:test"
    simulated = False

    def read(self, worker_ids, now):  # noqa: ANN001, ANN201
        return None


def test_disconnected_source_is_unavailable_not_dummy() -> None:
    layer = SkinTempLayer(source=BrokenSkinSource(), clock=FakeClock())
    layer.update(WORKERS, 1.0)
    assert layer.score("W-001", 1.0).status is ScoreStatus.UNAVAILABLE
    h = layer.health(1.0)
    assert h is not None and not h.simulated and h.last_error and h.state == "connecting"


class FixedSkinSource:
    source_id = "skin_temp:test"
    simulated = False

    def __init__(self, temps: dict[WorkerId, float]) -> None:
        self.temps = temps

    def read(self, worker_ids, now):  # noqa: ANN001, ANN201
        return {w: self.temps[w] for w in worker_ids if w in self.temps}


def test_deviation_is_against_the_mean_of_the_others() -> None:
    source = FixedSkinSource({"W-001": 35.0, "W-002": 34.0, "W-003": 33.0})
    layer = SkinTempLayer(source=source, policy=DummyDeviationRamp(-1, 2), clock=FakeClock())
    layer.update(WORKERS, 0.0)
    assert layer.reading("W-001", 0.0).deviation_c == pytest.approx(1.5)  # type: ignore[union-attr]
    s = layer.score("W-001", 0.0)
    # real source but placeholder policy -> still DUMMY
    assert s.status is ScoreStatus.DUMMY and s.score == pytest.approx(250 / 3)


def test_skin_temp_config_validation_and_dummy_params() -> None:
    with pytest.raises(ValueError):
        SkinTempConfig(min_workers=1)
    a = SkinTempLayer(SkinTempConfig(source="dummy", dummy=DummySkinTempConfig(seed=1)))
    b = SkinTempLayer(SkinTempConfig(source="dummy", dummy=DummySkinTempConfig(seed=2)))
    a.update(WORKERS, 0.0)
    b.update(WORKERS, 0.0)
    assert a.reading("W-001", 0.0) != b.reading("W-001", 0.0)


# --------------------------------------------------------------------------- wbgt


def test_wbgt_without_source_is_unavailable() -> None:
    layer = WbgtLayer(clock=FakeClock())
    layer.update(0.0)
    s = layer.score("W-001", 0.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.reason == "no WBGT source"
    assert layer.site(0.0).wbgt_c is None and layer.site(0.0).wbgt_status is ScoreStatus.UNAVAILABLE


def test_dummy_wbgt_is_the_same_for_every_worker() -> None:
    layer = WbgtLayer(WbgtConfig(source="dummy"), clock=FakeClock())
    layer.update(60.0)
    a, b = layer.score("W-001", 60.0), layer.score("W-002", 60.0)
    assert a.status is ScoreStatus.DUMMY and a.score == b.score
    site = layer.site(60.0)
    assert site.wbgt_status is ScoreStatus.DUMMY and 25 < site.wbgt_c < 33  # type: ignore[operator]
    assert layer.health(60.0).simulated  # type: ignore[union-attr]


def test_wbgt_goes_stale() -> None:
    layer = WbgtLayer(WbgtConfig(source="dummy", stale_s=120.0), clock=FakeClock())
    layer.update(0.0)
    assert layer.score("W-001", 120.0).available
    s = layer.score("W-001", 121.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.reason == "no recent WBGT reading"


class FixedWbgtSource:
    source_id = "wbgt:test"
    simulated = False

    def __init__(self, wbgt_c: float) -> None:
        self.wbgt_c = wbgt_c

    def read(self, now: float) -> WbgtReading:
        return WbgtReading(self.wbgt_c, now)


def test_wbgt_dummy_ramp() -> None:
    layer = WbgtLayer(source=FixedWbgtSource(29.0), policy=DummyWbgtRamp(25, 33))
    layer.update(0.0)
    assert layer.score("W-001", 0.0).score == pytest.approx(50.0)
    assert DummyWbgtRamp().score(40) == 100.0 and DummyWbgtRamp().score(20) == 0.0
