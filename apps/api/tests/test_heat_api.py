import asyncio
import json
import runpy
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from wbgt_pilot.app import create_app
from wbgt_pilot.event_store import EventStore
from wbgt_pilot.events import Event, EventState, EventType
from wbgt_pilot.heat import HeatStore
from wbgt_pilot.settings import Settings
from wbgt_pilot.simulated_hardware import SCENARIOS
from wbgt_pilot.workload import WorkloadStore


def current_payload(observed_at: datetime) -> dict[str, object]:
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


def outdoor_settings(tmp_path: Path, **overrides) -> Settings:
    kwargs = dict(
        data_dir=tmp_path,
        supervisor_username="supervisor",
        supervisor_password="correct horse battery staple",
        session_cookie_secure=False,
        site_environment="outdoor",
        site_latitude=10.82,
        site_longitude=106.63,
        heat_emulate=False,
        env_sensor_device_id=None,
        env_sensor_ingest_token=None,
    )
    kwargs.update(overrides)
    return Settings(**kwargs)


def login(client: TestClient) -> None:
    client.post(
        "/auth/login",
        json={"username": "supervisor", "password": "correct horse battery staple"},
    )


def test_heat_route_requires_authentication_and_exposes_high_estimate(tmp_path: Path) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    client = TestClient(
        create_app(
            settings=outdoor_settings(tmp_path),
            weather_transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json=current_payload(now))
            ),
        ),
        base_url="http://testserver",
    )

    assert client.get("/heat").status_code == 401
    login(client)
    response = client.get("/heat")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "available"
    assert body["risk"] == "high"
    assert body["estimate"] is True
    assert body["estimated_wbgt_c"] > body["action_limit_c"]
    assert body["model_version"] == "liljegren-thermofeel-2.2.0"
    assert body["weather"]["source"] == "open-meteo"
    assert body["weather"]["latitude"] == 10.82

    store = EventStore(tmp_path)
    heat_events = [event for event in store.list_recent() if event.event_type is EventType.HEAT]
    assert len(heat_events) == 1
    assert heat_events[0].state is EventState.ACTIVE
    assert store.pending_outbox_event_ids() == [heat_events[0].event_id]
    store.close()


def test_weather_outage_returns_unknown_without_losing_active_heat_event(tmp_path: Path) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    working = TestClient(
        create_app(
            settings=outdoor_settings(tmp_path),
            weather_transport=httpx.MockTransport(
                lambda _: httpx.Response(200, json=current_payload(now))
            ),
        ),
        base_url="http://testserver",
    )
    login(working)
    assert working.get("/heat").json()["risk"] == "high"
    heat_store = HeatStore(tmp_path)
    cached = heat_store.cached_weather("10.82:106.63")
    assert cached is not None
    heat_store.cache_weather(
        "10.82:106.63",
        replace(
            cached,
            fetched_at=now - timedelta(minutes=6),
            observed_at=now - timedelta(minutes=31),
        ),
    )
    heat_store.close()

    unavailable = TestClient(
        create_app(
            settings=outdoor_settings(tmp_path),
            weather_transport=httpx.MockTransport(lambda _: httpx.Response(503)),
        ),
        base_url="http://testserver",
    )
    login(unavailable)
    response = unavailable.get("/heat")

    assert response.json()["risk"] == "unknown"
    assert response.json()["controls"] == "maximum_predefined_controls_or_manual_measurement"
    store = EventStore(tmp_path)
    assert any(
        event.event_type is EventType.HEAT and event.state is EventState.ACTIVE
        for event in store.list_recent()
    )
    store.close()


def test_heat_route_exposes_fresh_calibrated_measurement_for_indoor_site(
    tmp_path: Path,
) -> None:
    now = datetime.now(UTC).replace(microsecond=0)
    measured_path = tmp_path / "measured-wbgt.json"
    measured_path.write_text(
        json.dumps(
            {
                "source_id": "wbgt-meter-01",
                "observed_at": now.isoformat(),
                "calibrated_at": (now - timedelta(days=30)).isoformat(),
                "natural_wet_bulb_c": 23.0,
                "globe_temperature_c": 25.0,
                "dry_bulb_c": 26.0,
            }
        ),
        encoding="utf-8",
    )
    settings = Settings(
        data_dir=tmp_path,
        supervisor_username="supervisor",
        supervisor_password="correct horse battery staple",
        site_environment="indoor",
        measured_wbgt_path=measured_path,
        heat_emulate=False,
        env_sensor_device_id=None,
        env_sensor_ingest_token=None,
    )
    client = TestClient(create_app(settings=settings), base_url="http://testserver")
    login(client)

    response = client.get("/heat")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "available"
    assert body["estimate"] is False
    assert body["model_version"] == "colocated-wbgt-sensor-indoor-v2"
    assert body["weather"] is None
    assert body["measurement"]["source_id"] == "wbgt-meter-01"
    assert body["estimated_wbgt_c"] == pytest.approx(23.6)


def test_heat_emulation_serves_synthetic_caution_data_without_weather(tmp_path: Path) -> None:
    # Given: a demo deployment with heat emulation enabled
    # When: the supervisor requests heat screening (no weather transport at all)
    # Then: emulated values are available and never reach the action limit
    client = TestClient(
        create_app(settings=outdoor_settings(tmp_path, heat_emulate=True)),
        base_url="http://testserver",
    )
    login(client)

    response = client.get("/heat")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "available"
    assert body["risk"] == "caution"
    assert body["reason"] == "emulated_demo_data"
    assert body["estimated_wbgt_c"] < body["action_limit_c"]
    assert body["weather"] is None
    assert body["assessment_source"] == "demo"
    assert body["metrics"]["temperature_c"]["value"] == 30
    assert body["metrics"]["relative_humidity_percent"]["value"] == 60


@pytest.mark.parametrize("level", ["high", "caution", "unknown"])
@pytest.mark.parametrize("temperature,humidity", [(38.25, 80.5), (0, 0)])
def test_demo_levels_metrics_sensor_override_and_alerts(
    tmp_path: Path,
    level: str,
    temperature: float,
    humidity: float,
) -> None:
    def unexpected(_: httpx.Request) -> httpx.Response:
        pytest.fail("explicit heat simulation must not request weather")

    settings = outdoor_settings(
        tmp_path,
        heat_emulate=True,
        heat_demo_risk=level,
        heat_demo_temperature_c=temperature,
        heat_demo_humidity_percent=humidity,
        env_sensor_device_id="local-01",
        env_sensor_ingest_token="test-device-token",
        ntfy_endpoint="https://notify.example/private",
        ntfy_token="test-only-token",
    )
    app = create_app(settings=settings, weather_transport=httpx.MockTransport(unexpected))
    client = TestClient(app, base_url="http://testserver")
    client.post(
        "/sensors/env-telemetry",
        headers={"X-Device-Token": "test-device-token"},
        json={"device_id": "local-01", "temperature_c": 20, "relative_humidity_percent": 50},
    )
    login(client)
    for _ in range(3):
        body = client.get("/heat").json()
        assert body["risk"] == level
        assert body["simulated"] and body["risk_overridden"]
        assert body["metrics"]["temperature_c"]["value"] == temperature
        assert body["metrics"]["relative_humidity_percent"]["value"] == humidity
        assert body["weather"] is None and body["measurement"] is None
    assert client.get("/settings").json()["notification_delivery"] == "disabled"
    assert client.get("/settings").json()["site_id"] == "demo-heat"
    events = client.get("/events").json()
    assert len(events) == (1 if level == "high" else 0)
    if level == "high":
        event = events[0]
        assert event["source_id"] == "demo-heat"
        assert event["model_version"] == "forced-heat-demo-v1"
        assert_sse_event(app, event["event_id"], "demo-heat")
        assert (
            client.post(
                f"/events/{event['event_id']}/acknowledge",
                headers={"X-CSRF-Token": client.cookies["wbgt_csrf"]},
            ).status_code
            == 200
        )
        client.get("/heat")
        assert len(client.get("/events").json()) == 1


def assert_sse_event(app, event_id: str, source_id: str) -> None:
    endpoint = next(route.endpoint for route in app.routes if route.path == "/event-stream")

    async def connected() -> bool:
        return False

    async def read_event() -> None:
        response = await endpoint(SimpleNamespace(is_disconnected=connected), last_event_id="0")
        try:
            chunk = await anext(response.body_iterator)
            assert "event: event-state" in chunk
            assert event_id in chunk
            assert source_id in chunk
        finally:
            await response.body_iterator.aclose()

    asyncio.run(read_event())


@pytest.mark.parametrize("level", ["caution", "unknown"])
def test_lower_demo_levels_do_not_clear_existing_alert(tmp_path: Path, level: str) -> None:
    store = EventStore(tmp_path)
    event = Event.new(EventType.HEAT, "demo-heat", datetime.now(UTC))
    event = event.transition(EventState.MODEL_CONFIRMED).transition(EventState.ACTIVE)
    store.create(event, idempotency_key="existing-demo")
    client = TestClient(
        create_app(
            settings=outdoor_settings(
                tmp_path,
                heat_emulate=True,
                heat_demo_risk=level,
            )
        )
    )
    login(client)
    assert client.get("/heat").json()["risk"] == level
    assert store.get(event.event_id).state is EventState.ACTIVE
    assert len(store.list_recent()) == 1
    store.close()


@pytest.mark.parametrize("environment", ["indoor", "outdoor"])
def test_measurement_only_high_alert_is_deduplicated_and_streamed(
    tmp_path: Path, environment: str
) -> None:
    path = tmp_path / "meter.json"
    now = datetime.now(UTC)
    path.write_text(
        json.dumps(
            dict(
                source_id="wbgt-meter-01",
                observed_at=now.isoformat(),
                calibrated_at=(now - timedelta(days=1)).isoformat(),
                natural_wet_bulb_c=30,
                globe_temperature_c=35,
                dry_bulb_c=33,
            )
        )
    )
    app = create_app(
        settings=outdoor_settings(
            tmp_path,
            site_environment=environment,
            site_latitude=None,
            site_longitude=None,
            measured_wbgt_path=path,
        )
    )
    client = TestClient(app)
    login(client)
    assert client.get("/heat").json()["risk"] == "high"
    client.get("/heat")
    events = client.get("/events").json()
    assert len(events) == 1
    assert events[0]["source_id"] == "wbgt-meter-01"
    assert_sse_event(app, events[0]["event_id"], "wbgt-meter-01")


def test_direct_api_emulation_isolates_stores_before_initialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("HEAT_EMULATE", "true")
    monkeypatch.setenv("HEAT_DEMO_RISK", "high")
    monkeypatch.setenv("SUPERVISOR_USERNAME", "supervisor")
    monkeypatch.setenv("SUPERVISOR_PASSWORD", "correct horse battery staple")
    client = TestClient(create_app())
    login(client)
    assert client.get("/heat").json()["simulated"]
    assert client.get("/settings").json()["site_id"] == "demo-heat"
    assert (tmp_path / "demo" / "heat.sqlite3").exists()
    assert not (tmp_path / "heat.sqlite3").exists()
    assert not (tmp_path / "events.sqlite3").exists()


@pytest.mark.parametrize(
    ("flag", "directory"),
    [
        ("HEAT_EMULATE", "unused"),
        ("DEMO_MODE", "unused"),
        ("HEAT_SIMULATION", "unused"),
        (None, "demo/indoor"),
        (None, "demo/outdoor"),
    ],
)
def test_dispatcher_refuses_demo_before_opening_stores(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    flag: str | None,
    directory: str,
) -> None:
    data_dir = tmp_path / directory
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    if flag is not None:
        monkeypatch.setenv(flag, "true")
    monkeypatch.setenv("NTFY_ENDPOINT", "https://notify.example/private")
    monkeypatch.setenv("NTFY_TOKEN", "test-only-token")
    script = Path(__file__).resolve().parents[1] / "run_notification_dispatcher.py"
    with pytest.raises(SystemExit, match="External notifications are disabled"):
        runpy.run_path(str(script), run_name="__main__")
    assert not data_dir.exists()


@pytest.mark.parametrize(
    ("score", "camera", "age_seconds", "enabled", "source", "effective", "risk"),
    [
        (0.20, "camera-01", 0, True, "camera", "heavy", "high"),
        (0.01, "camera-01", 0, True, "camera", "moderate", "caution"),
        (0.20, "other-camera", 0, True, "configured", "moderate", "caution"),
        (0.20, "camera-01", 60, True, "configured", "moderate", "caution"),
        (0.20, "camera-01", 0, False, "configured", "moderate", "caution"),
    ],
)
def test_camera_workload_can_raise_screening_risk_without_lowering_floor(
    tmp_path: Path,
    score: float,
    camera: str,
    age_seconds: int,
    enabled: bool,
    source: str,
    effective: str,
    risk: str,
) -> None:
    now = datetime.now(UTC)
    path = tmp_path / "meter.json"
    path.write_text(
        json.dumps(
            {
                "source_id": "wbgt-meter-01",
                "observed_at": now.isoformat(),
                "calibrated_at": (now - timedelta(days=1)).isoformat(),
                "natural_wet_bulb_c": 24,
                "globe_temperature_c": 24,
                "dry_bulb_c": 24,
            }
        )
    )
    WorkloadStore(tmp_path).publish(camera, now - timedelta(seconds=age_seconds), "pose-v1", score)
    settings = outdoor_settings(
        tmp_path,
        workload_camera_enabled=enabled,
        worker_stale_after_seconds=30,
        heat_workload="moderate",
        measured_wbgt_path=path,
        weather_fallback_enabled=False,
    )
    with TestClient(create_app(settings=settings)) as client:
        login(client)
        response = client.get("/heat")
        assert response.status_code == 200
        assessment = response.json()
        assert assessment["risk"] == risk
        assert assessment["estimated_wbgt_c"] == pytest.approx(24)
        assert assessment["action_limit_c"] == (23 if effective == "heavy" else 25)
        assert assessment["workload"]["configured"] == "moderate"
        assert assessment["workload"]["effective"] == effective
        assert assessment["workload"]["source"] == source
        assert assessment["workload"]["score"] == (score if source == "camera" else None)
        unavailable = "camera_workload_unavailable_or_stale" in assessment["warnings"]
        assert unavailable == (enabled and source != "camera")


@pytest.mark.parametrize(
    ("environment", "replay_score", "workload_source", "expected_risk"),
    [
        ("indoor", None, "simulated", "caution"),
        ("indoor", 0.24, "camera", "high"),
        ("outdoor", None, "simulated", "high"),
    ],
)
def test_simulated_hardware_calculates_heat_and_isolates_demo_data(
    tmp_path: Path,
    environment: str,
    replay_score: float | None,
    workload_source: str,
    expected_risk: str,
) -> None:
    def unexpected_weather(_: httpx.Request) -> httpx.Response:
        pytest.fail("simulation must not request live weather")

    settings = outdoor_settings(
        tmp_path,
        site_environment=environment,
        heat_simulation=True,
        heat_workload="moderate",
        workload_camera_enabled=replay_score is not None,
        ntfy_endpoint="http://localhost:8080/demo",
    )
    runtime = settings.for_runtime()
    assert runtime.data_dir == tmp_path / "demo" / environment
    assert runtime.for_runtime().data_dir == runtime.data_dir
    if replay_score is not None:
        store = WorkloadStore(runtime.data_dir)
        store.publish("camera-01", datetime.now(UTC), "pose", replay_score)
    app = create_app(settings=settings, weather_transport=httpx.MockTransport(unexpected_weather))
    with TestClient(app) as client:
        login(client)
        response = client.get("/heat")
        assert response.status_code == 200
        body = response.json()
        assert body["environment"] == environment
        assert body["assessment_source"] == "simulation"
        assert body["simulated"] is True
        assert body["risk_overridden"] is False
        assert body["risk"] == expected_risk
        assert (
            body["model_version"]
            == {
                "indoor": "env-sensor-stull-wetbulb-v1",
                "outdoor": "liljegren-thermofeel-2.2.0",
            }[environment]
        )
        assert body["estimated_wbgt_c"] == pytest.approx(
            {"indoor": 23.34, "outdoor": 34.795}[environment], abs=0.30
        )
        assert body["workload"]["source"] == workload_source
        assert body["workload"]["camera"] == ("camera-01" if replay_score is not None else None)
        profile = SCENARIOS[environment]
        assert profile.infrared_frame().shape == (24, 32)
        metrics = body["metrics"]
        surface = metrics["infrared_surface_c"]
        assert surface["value"] == pytest.approx(profile.infrared_surface_c())
        assert surface["value"] > metrics["temperature_c"]["value"]
        assert metrics["infrared_delta_c"]["value"] == pytest.approx(
            surface["value"] - profile.temperature_c
        )
        assert not surface["contributes_to_wbgt"]
        assert not metrics["infrared_delta_c"]["contributes_to_wbgt"]
        assert client.get("/settings").json()["notification_delivery"] == "disabled"
        assert client.get("/settings").json()["weather_fallback_enabled"] is False
        assert len(client.get("/events").json()) == (1 if expected_risk == "high" else 0)
    assert not (tmp_path / "heat.sqlite3").exists()
    assert (runtime.data_dir / "heat.sqlite3").is_file()
