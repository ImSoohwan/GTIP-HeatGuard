import asyncio
import json
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from wbgt_pilot.env_sensor import EnvSensorReader, EnvSensorStore, EnvTelemetry
from wbgt_pilot.heat import (
    Acclimatization,
    Clothing,
    HeatPolicy,
    HeatSample,
    HeatScreeningService,
    HeatStore,
    MeasuredWbgtObservation,
    RiskLevel,
    Workload,
    assess_estimate,
    assess_measured,
    estimate_wbgt,
    estimate_wet_bulb_c,
    weighted_average,
)
from wbgt_pilot.measured_wbgt import MeasuredWbgtFileReader
from wbgt_pilot.weather import OpenMeteoClient, WeatherObservation

NOW = datetime(2026, 8, 7, 7, tzinfo=UTC)


def observation(observed_at: datetime = NOW, temperature_c: float = 35.0) -> WeatherObservation:
    return WeatherObservation(
        source="open-meteo",
        observed_at=observed_at,
        fetched_at=NOW,
        latitude=10.82,
        longitude=106.63,
        temperature_c=temperature_c,
        relative_humidity_percent=60.0,
        surface_pressure_hpa=1000.0,
        wind_speed_m_s=2.0,
        shortwave_radiation_w_m2=800.0,
        direct_radiation_w_m2=600.0,
        direct_normal_irradiance_w_m2=750.0,
    )


def weather_payload(observed_at: datetime) -> dict[str, object]:
    return {
        "latitude": 10.82,
        "longitude": 106.63,
        "current_units": {
            "temperature_2m": "°C",
            "relative_humidity_2m": "%",
            "surface_pressure": "hPa",
            "wind_speed_10m": "m/s",
            "shortwave_radiation_instant": "W/m²",
            "direct_radiation_instant": "W/m²",
            "direct_normal_irradiance_instant": "W/m²",
        },
        "current": {
            "time": observed_at.isoformat().replace("+00:00", "Z"),
            "temperature_2m": 35.0,
            "relative_humidity_2m": 60.0,
            "surface_pressure": 1000.0,
            "wind_speed_10m": 2.0,
            "shortwave_radiation_instant": 800.0,
            "direct_radiation_instant": 600.0,
            "direct_normal_irradiance_instant": 750.0,
        },
    }


def test_liljegren_formula_matches_reference_library_result() -> None:
    assert estimate_wbgt(observation()) == pytest.approx(34.7952, abs=0.001)


def test_sixty_minute_weighting_uses_sample_duration() -> None:
    samples = [
        HeatSample(observation(NOW - timedelta(minutes=60)), 20.0),
        HeatSample(observation(NOW - timedelta(minutes=30)), 30.0),
    ]

    assert weighted_average(samples, NOW - timedelta(minutes=60), NOW) == 25.0


def test_threshold_boundary_and_clothing_adjustment_are_conservative() -> None:
    baseline = HeatPolicy(Workload.MODERATE, Acclimatization.UNACCLIMATIZED, Clothing.WORK_CLOTHES)
    protected = HeatPolicy(
        Workload.MODERATE,
        Acclimatization.UNACCLIMATIZED,
        Clothing.DOUBLE_LAYER_CLOTH,
    )

    at_limit = HeatSample(observation(), baseline.action_limit_c)
    assessment = assess_estimate(at_limit, [at_limit], baseline, None, NOW)

    assert baseline.action_limit_c == 25.0
    assert protected.action_limit_c == 22.0
    assert assessment.risk is RiskLevel.HIGH


def test_remote_estimate_cannot_lower_previously_raised_risk() -> None:
    policy = HeatPolicy(Workload.MODERATE, Acclimatization.UNACCLIMATIZED, Clothing.WORK_CLOTHES)
    lower = HeatSample(observation(), 20.0)

    assessment = assess_estimate(lower, [lower], policy, RiskLevel.HIGH, NOW)

    assert assessment.risk is RiskLevel.HIGH


def test_weighting_reports_partial_window_coverage() -> None:
    policy = HeatPolicy(Workload.MODERATE, Acclimatization.UNACCLIMATIZED, Clothing.WORK_CLOTHES)
    recent = HeatSample(observation(NOW - timedelta(minutes=15)), 24.0)

    assessment = assess_estimate(recent, [recent], policy, None, NOW)

    assert assessment.weighting_coverage_minutes == 15.0


def test_measured_input_uses_hysteresis_before_lowering_high_state() -> None:
    policy = HeatPolicy(Workload.MODERATE, Acclimatization.UNACCLIMATIZED, Clothing.WORK_CLOTHES)
    within_band = MeasuredWbgtObservation(NOW, 24.0, 25.0, 25.0)
    below_band = MeasuredWbgtObservation(NOW, 22.0, 23.0, 23.0)

    held = assess_measured(within_band, policy, RiskLevel.HIGH)
    cleared = assess_measured(below_band, policy, RiskLevel.HIGH)

    assert held.risk is RiskLevel.HIGH
    assert cleared.risk is RiskLevel.CAUTION


def test_indoor_without_sensor_is_unknown(tmp_path: Path) -> None:
    store = HeatStore(tmp_path)
    service = HeatScreeningService(
        OpenMeteoClient(),
        store,
        environment="indoor",
        latitude=None,
        longitude=None,
        max_age=timedelta(minutes=30),
        policy=HeatPolicy(
            Workload.MODERATE,
            Acclimatization.UNACCLIMATIZED,
            Clothing.WORK_CLOTHES,
        ),
    )

    assessment = asyncio.run(service.screen(NOW))

    assert assessment.risk is RiskLevel.UNKNOWN
    assert assessment.reason == "site_coordinates_required"
    store.close()


def test_stale_weather_is_unknown_and_requires_manual_controls(tmp_path: Path) -> None:
    payload = weather_payload(NOW - timedelta(minutes=31))
    service = HeatScreeningService(
        OpenMeteoClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))),
        HeatStore(tmp_path),
        environment="outdoor",
        latitude=10.82,
        longitude=106.63,
        max_age=timedelta(minutes=30),
        policy=HeatPolicy(
            Workload.MODERATE,
            Acclimatization.UNACCLIMATIZED,
            Clothing.WORK_CLOTHES,
        ),
    )

    assessment = asyncio.run(service.screen(NOW))

    assert assessment.risk is RiskLevel.UNKNOWN
    assert assessment.reason == "weather_stale"
    assert assessment.controls == "maximum_predefined_controls_or_manual_measurement"


def test_recent_weather_is_reused_without_repeated_provider_calls(tmp_path: Path) -> None:
    calls = 0
    payload = weather_payload(NOW)

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=payload)

    store = HeatStore(tmp_path)
    service = HeatScreeningService(
        OpenMeteoClient(transport=httpx.MockTransport(handler)),
        store,
        environment="outdoor",
        latitude=10.82,
        longitude=106.63,
        max_age=timedelta(minutes=30),
        policy=HeatPolicy(
            Workload.MODERATE,
            Acclimatization.UNACCLIMATIZED,
            Clothing.WORK_CLOTHES,
        ),
    )

    asyncio.run(service.screen(NOW))
    asyncio.run(service.screen(NOW + timedelta(minutes=4)))

    assert calls == 1
    store.close()


@pytest.mark.parametrize("environment", ["indoor", "outdoor"])
def test_fresh_weather_older_than_weighting_window_is_usable(
    tmp_path: Path, environment: str
) -> None:
    store = HeatStore(tmp_path)
    payload = weather_payload(NOW - timedelta(minutes=90))
    result = asyncio.run(
        service_for(
            store,
            lambda _: httpx.Response(200, json=payload),
            environment=environment,
            max_age=timedelta(minutes=120),
        ).screen(NOW)
    )
    assert result.status == "available"
    assert result.estimated_wbgt_c is not None
    assert result.weighted_wbgt_c is None
    assert result.weighting_coverage_minutes == 0
    store.close()


@pytest.mark.parametrize("environment", ["indoor", "outdoor"])
def test_auxiliary_weather_failure_cannot_invalidate_calibrated_measurement(
    tmp_path: Path,
    environment: str,
) -> None:
    path = tmp_path / "meter.json"
    path.write_text(
        json.dumps(
            dict(
                source_id="meter",
                observed_at=NOW.isoformat(),
                calibrated_at=(NOW - timedelta(days=1)).isoformat(),
                natural_wet_bulb_c=23,
                globe_temperature_c=25,
                dry_bulb_c=26,
            )
        )
    )
    reader = MeasuredWbgtFileReader(
        path, max_age=timedelta(minutes=5), calibration_max_age=timedelta(days=365)
    )
    store = HeatStore(tmp_path)
    result = asyncio.run(
        service_for(store, environment=environment, measured_reader=reader).screen(NOW)
    )
    assert result.assessment_source == "calibrated_measurement"
    assert result.estimated_wbgt_c == pytest.approx(23.6 if environment == "indoor" else 23.7)
    assert result.risk is RiskLevel.CAUTION
    assert "weather_unavailable" in result.warnings
    assert result.observation is None
    assert "relative_humidity_percent" not in result.metrics
    store.close()


@pytest.mark.parametrize("payload", [{}, {"current": None}])
def test_malformed_weather_is_explicitly_unavailable(tmp_path: Path, payload: dict) -> None:
    store = HeatStore(tmp_path)
    result = asyncio.run(
        service_for(store, lambda _: httpx.Response(200, json=payload)).screen(NOW)
    )
    assert result.reason == "weather_unavailable"
    assert result.metrics == {}
    assert result.estimated_wbgt_c is None
    store.close()


POLICY = HeatPolicy(Workload.MODERATE, Acclimatization.UNACCLIMATIZED, Clothing.WORK_CLOTHES)


def service_for(store: HeatStore, handler=None, **overrides) -> HeatScreeningService:
    options = dict(
        environment="outdoor",
        latitude=10.82,
        longitude=106.63,
        max_age=timedelta(minutes=30),
        policy=POLICY,
    )
    options.update(overrides)
    transport = httpx.MockTransport(handler or (lambda _: httpx.Response(503)))
    return HeatScreeningService(OpenMeteoClient(transport=transport), store, **options)


def local_reader() -> tuple[EnvSensorStore, EnvSensorReader]:
    store = EnvSensorStore()
    reader = EnvSensorReader(store, device_id="local-01", max_age=timedelta(minutes=5))
    return store, reader


@pytest.mark.parametrize("environment,expected", [("indoor", 23.6), ("outdoor", 23.7)])
def test_measured_environment_formulas(environment: str, expected: float) -> None:
    reading = MeasuredWbgtObservation(NOW, 23, 25, 26)
    result = assess_measured(reading, POLICY, None, environment=environment)
    assert result.estimated_wbgt_c == pytest.approx(expected)
    assert result.model_version == f"colocated-wbgt-sensor-{environment}-v2"


@pytest.mark.parametrize("risk", list(RiskLevel))
def test_demo_never_fetches_weather_or_mutates_real_history(
    tmp_path: Path, risk: RiskLevel
) -> None:
    store = HeatStore(tmp_path)
    store.set_risk(RiskLevel.HIGH, NOW)

    def unexpected(_: httpx.Request) -> httpx.Response:
        pytest.fail("demo requested weather")

    service = service_for(
        store,
        unexpected,
        emulate=True,
        demo_risk=risk,
        demo_temperature_c=38.25,
        demo_humidity_percent=80.5,
    )
    result = asyncio.run(service.screen(NOW))
    again = asyncio.run(service.screen(NOW + timedelta(hours=2)))
    assert result.risk is risk
    assert result.observation is None
    assert result.simulated and result.risk_overridden
    assert result.metrics["temperature_c"].value == 38.25
    assert result.metrics["relative_humidity_percent"].value == 80.5
    assert all(m.source == "demo" and not m.contributes_to_wbgt for m in result.metrics.values())
    assert result.observed_at == again.observed_at
    assert result.estimated_wbgt_c == (
        None
        if risk is RiskLevel.UNKNOWN
        else POLICY.action_limit_c + (2 if risk is RiskLevel.HIGH else -2)
    )
    assert store.risk() is RiskLevel.HIGH
    assert store.cached_weather("10.82:106.63") is None
    with sqlite3.connect(tmp_path / "heat.sqlite3") as connection:
        assert connection.execute("SELECT count(*) FROM scoped_heat_samples").fetchone()[0] == 0
    store.close()


@pytest.mark.parametrize("environment", ["indoor", "outdoor"])
def test_fallback_disabled_never_requests_weather(tmp_path: Path, environment: str) -> None:
    def unexpected(_: httpx.Request) -> httpx.Response:
        pytest.fail("disabled weather fallback requested weather")

    store = HeatStore(tmp_path)
    result = asyncio.run(
        service_for(
            store, unexpected, environment=environment, weather_fallback_enabled=False
        ).screen(NOW)
    )
    assert result.reason == "weather_fallback_disabled"
    assert result.risk is RiskLevel.UNKNOWN
    store.close()


def test_weather_refresh_serialization_backoff_and_expiry(tmp_path: Path) -> None:
    calls = 0

    async def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return httpx.Response(200, json=weather_payload(NOW)) if calls == 1 else httpx.Response(503)

    store = HeatStore(tmp_path)
    service = service_for(store, handler)

    async def check() -> None:
        results = await asyncio.gather(*(service.screen(NOW) for _ in range(8)))
        assert calls == 1
        assert all(result.status == "available" for result in results)
        fresh = await service.screen(NOW + timedelta(minutes=6))
        assert calls == 2
        assert fresh.status == "available"
        assert "weather_unavailable" in fresh.warnings
        await service.screen(NOW + timedelta(minutes=6, seconds=30))
        assert calls == 2
        await service.screen(NOW + timedelta(minutes=7))
        assert calls == 3
        expired = await service.screen(NOW + timedelta(minutes=31))
        assert expired.status == "unknown"
        assert expired.observation is None
        assert expired.metrics == {}
        assert store.risk() is RiskLevel.HIGH

    asyncio.run(check())
    store.close()


def test_indoor_proxy_stale_sensor_fallback_and_recovery(tmp_path: Path) -> None:
    store = HeatStore(tmp_path)
    local_store, reader = local_reader()
    local_store.record(EnvTelemetry("local-01", 28, 65, NOW - timedelta(minutes=6), NOW))
    service = service_for(
        store,
        lambda _: httpx.Response(200, json=weather_payload(NOW)),
        environment="indoor",
        env_reader=reader,
    )
    proxy = asyncio.run(service.screen(NOW))
    assert proxy.assessment_source == "indoor_weather_proxy"
    assert proxy.measurement is None
    assert "env_sensor_unavailable_or_stale" in proxy.warnings
    assert "outdoor_weather_proxy_not_indoor_measurement" in proxy.warnings
    assert "obtain_indoor_measurement" in proxy.controls
    assert proxy.estimated_wbgt_c == pytest.approx(0.7 * estimate_wet_bulb_c(35, 60) + 0.3 * 35)
    assert not proxy.metrics["wind_speed_m_s"].contributes_to_wbgt
    local_store.record(EnvTelemetry("local-01", 28, 65, NOW, NOW))
    recovered = asyncio.run(service.screen(NOW))
    assert recovered.assessment_source == "local_estimate"
    assert recovered.metrics["temperature_c"].value == 28
    assert recovered.metrics["relative_humidity_percent"].value == 65
    assert recovered.metrics["temperature_c"].source == "local-01"
    assert "env_sensor_unavailable_or_stale" not in recovered.warnings
    store.close()


def test_local_outside_indoor_model_keeps_values_without_substituting_weather(
    tmp_path: Path,
) -> None:
    store = HeatStore(tmp_path)
    local_store, reader = local_reader()
    local_store.record(EnvTelemetry("local-01", 55, 100, NOW, NOW))
    result = asyncio.run(
        service_for(
            store,
            lambda _: httpx.Response(200, json=weather_payload(NOW)),
            environment="indoor",
            env_reader=reader,
        ).screen(NOW)
    )
    assert result.risk is RiskLevel.UNKNOWN
    assert result.reason == "env_sensor_outside_model_envelope"
    assert result.metrics["temperature_c"].value == 55
    assert result.metrics["relative_humidity_percent"].value == 100
    assert not result.metrics["temperature_c"].contributes_to_wbgt
    store.close()


def test_outdoor_fusion_preserves_local_values_and_recomputes_with_cached_weather(
    tmp_path: Path,
) -> None:
    calls = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=weather_payload(NOW))

    store = HeatStore(tmp_path)
    local_store, reader = local_reader()
    local_store.record(EnvTelemetry("local-01", 28, 70, NOW, NOW))
    service = service_for(store, handler, env_reader=reader)
    first = asyncio.run(service.screen(NOW))
    assert first.assessment_source == "mixed_weather_estimate"
    assert first.estimated_wbgt_c == pytest.approx(
        estimate_wbgt(replace(observation(), temperature_c=28, relative_humidity_percent=70))
    )
    assert first.observation.temperature_c == 35
    assert first.metrics["temperature_c"].value == 28
    assert first.metrics["relative_humidity_percent"].value == 70
    assert first.metrics["wind_speed_m_s"].contributes_to_wbgt
    later = NOW + timedelta(minutes=1)
    local_store.record(EnvTelemetry("local-01", 30, 75, later, later))
    second = asyncio.run(service.screen(later))
    assert second.estimated_wbgt_c != first.estimated_wbgt_c
    assert second.metrics["temperature_c"].observed_at == later
    assert calls == 1
    unavailable = asyncio.run(
        service_for(store, env_reader=reader, weather_fallback_enabled=False).screen(later)
    )
    assert unavailable.risk is RiskLevel.UNKNOWN
    assert unavailable.metrics["temperature_c"].value == 30
    store.close()


@pytest.mark.parametrize("failure", ["missing", "malformed", "stale", "uncalibrated"])
def test_unusable_measurement_falls_back_then_recovers(tmp_path: Path, failure: str) -> None:
    path = tmp_path / "measurement.json"
    payload = dict(
        source_id="meter-01",
        observed_at=NOW.isoformat(),
        calibrated_at=(NOW - timedelta(days=1)).isoformat(),
        natural_wet_bulb_c=23,
        globe_temperature_c=25,
        dry_bulb_c=26,
    )
    if failure != "missing":
        invalid = dict(payload)
        if failure == "stale":
            invalid["observed_at"] = (NOW - timedelta(minutes=6)).isoformat()
        elif failure == "uncalibrated":
            invalid["calibrated_at"] = (NOW - timedelta(days=366)).isoformat()
        path.write_text("{}" if failure == "malformed" else json.dumps(invalid))
    reader = MeasuredWbgtFileReader(
        path, max_age=timedelta(minutes=5), calibration_max_age=timedelta(days=365)
    )
    store = HeatStore(tmp_path)
    service = service_for(
        store,
        lambda _: httpx.Response(200, json=weather_payload(NOW)),
        environment="indoor",
        measured_reader=reader,
    )
    fallback = asyncio.run(service.screen(NOW))
    assert fallback.assessment_source == "indoor_weather_proxy"
    assert "measured_wbgt_unavailable_or_stale" in fallback.warnings
    path.write_text(json.dumps(payload))
    recovered = asyncio.run(service.screen(NOW))
    assert recovered.assessment_source == "calibrated_measurement"
    assert recovered.estimated_wbgt_c == pytest.approx(23.6)
    assert recovered.metrics["temperature_c"].value == 26
    assert recovered.metrics["relative_humidity_percent"].source == "open-meteo"
    assert not recovered.metrics["relative_humidity_percent"].contributes_to_wbgt
    payload["relative_humidity_percent"] = 72
    path.write_text(json.dumps(payload))
    local_humidity = asyncio.run(service.screen(NOW))
    assert local_humidity.metrics["relative_humidity_percent"].value == 72
    assert local_humidity.metrics["relative_humidity_percent"].source == "meter-01"
    no_weather = asyncio.run(
        service_for(
            store, measured_reader=reader, environment="indoor", latitude=None, longitude=None
        ).screen(NOW)
    )
    assert no_weather.estimated_wbgt_c == recovered.estimated_wbgt_c
    assert no_weather.risk is recovered.risk
    assert "site_coordinates_required" in no_weather.warnings
    store.close()


def test_cache_and_history_isolate_location_environment_and_source(tmp_path: Path) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        location = (float(request.url.params["latitude"]), float(request.url.params["longitude"]))
        calls.append(location)
        payload = weather_payload(NOW)
        payload.update(latitude=location[0], longitude=location[1])
        return httpx.Response(200, json=payload)

    store = HeatStore(tmp_path)
    asyncio.run(service_for(store, handler).screen(NOW))
    asyncio.run(service_for(store, handler, environment="indoor").screen(NOW))
    local_store, reader = local_reader()
    local_store.record(EnvTelemetry("local-01", 20, 50, NOW, NOW))
    mixed = asyncio.run(service_for(store, handler, env_reader=reader).screen(NOW))
    assert mixed.weighted_wbgt_c == mixed.estimated_wbgt_c
    assert mixed.estimated_wbgt_c < POLICY.action_limit_c
    assert mixed.risk is RiskLevel.HIGH
    asyncio.run(service_for(store, handler, latitude=21.0245, longitude=105.84117).screen(NOW))
    assert calls == [(10.82, 106.63), (21.0245, 105.84117)]
    with sqlite3.connect(tmp_path / "heat.sqlite3") as connection:
        assert (
            connection.execute("SELECT count(DISTINCT scope) FROM scoped_heat_samples").fetchone()[
                0
            ]
            == 4
        )
    store.close()
