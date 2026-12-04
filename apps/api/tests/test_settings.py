from pathlib import Path

import pytest
from pydantic import ValidationError

from wbgt_pilot.settings import Settings


def test_settings_when_retention_exceeds_policy_limit_rejects_configuration() -> None:
    # Given: a deployment configured beyond the seven-day retention policy
    # When: settings are constructed at the process boundary
    # Then: startup configuration is rejected
    with pytest.raises(ValidationError):
        Settings(snapshot_retention_days=8)


def test_settings_when_camera_path_is_empty_rejects_configuration() -> None:
    # Given: a deployment without a camera path
    # When: settings are constructed at the process boundary
    # Then: startup configuration is rejected
    with pytest.raises(ValidationError):
        Settings(camera_path="")


def test_settings_when_site_id_is_empty_rejects_configuration() -> None:
    # Given: a deployment without its one configured pilot site
    # When: settings are constructed at the process boundary
    # Then: startup configuration is rejected
    with pytest.raises(ValidationError):
        Settings(site_id="")


def test_settings_when_supervisor_password_is_short_rejects_configuration() -> None:
    with pytest.raises(ValidationError):
        Settings(supervisor_username="supervisor", supervisor_password="too-short")


def test_settings_when_remote_ntfy_is_unauthenticated_rejects_configuration() -> None:
    with pytest.raises(ValidationError, match="requires an access token"):
        Settings(
            ntfy_endpoint="https://notify.example/private-topic",
            supervisor_username="supervisor",
            supervisor_password="correct horse battery staple",
        )


def test_settings_when_remote_ntfy_uses_plain_http_rejects_configuration() -> None:
    with pytest.raises(ValidationError, match="must use HTTPS"):
        Settings(
            ntfy_endpoint="http://notify.example/private-topic",
            ntfy_token="private-access-token",
            supervisor_username="supervisor",
            supervisor_password="correct horse battery staple",
        )


def test_settings_when_loopback_ntfy_is_self_hosted_allows_no_token() -> None:
    settings = Settings(
        ntfy_endpoint="http://127.0.0.1:8080/private-topic",
        supervisor_username="supervisor",
        supervisor_password="correct horse battery staple",
    )

    assert settings.ntfy_token is None


def test_settings_when_only_one_mediamtx_reader_credential_exists_rejects_config() -> None:
    with pytest.raises(ValidationError, match="must be configured together"):
        Settings(
            supervisor_username="supervisor",
            supervisor_password="correct horse battery staple",
            mtx_reader_user="reader",
            mtx_reader_password=None,
        )


def test_settings_when_mediamtx_webrtc_endpoint_is_remote_rejects_config() -> None:
    with pytest.raises(ValidationError, match="WebRTC endpoint must be loopback-only"):
        Settings(
            mediamtx_webrtc_url="http://192.0.2.1:8889",
            supervisor_username="supervisor",
            supervisor_password="correct horse battery staple",
        )


def test_settings_allow_sensor_only_outdoor_operation_without_coordinates() -> None:
    settings = Settings(site_environment="outdoor")
    assert settings.site_latitude is None
    assert settings.site_longitude is None


@pytest.mark.parametrize("coordinates", [{"site_latitude": 21.0}, {"site_longitude": 105.0}])
def test_settings_require_coordinate_pairs(coordinates: dict) -> None:
    with pytest.raises(ValidationError, match="latitude and longitude together"):
        Settings(**coordinates)


def test_settings_when_outdoor_coordinates_exist_accepts_conservative_defaults() -> None:
    settings = Settings(
        site_environment="outdoor",
        site_latitude=10.82,
        site_longitude=106.63,
        supervisor_username="supervisor",
        supervisor_password="correct horse battery staple",
    )

    assert settings.heat_workload == "moderate"
    assert settings.heat_acclimatization == "unacclimatized"


def test_settings_when_env_sensor_token_missing_rejects_configuration() -> None:
    with pytest.raises(ValidationError, match="must be set together"):
        Settings(
            env_sensor_device_id="env-sensor-01",
            env_sensor_ingest_token=None,
            supervisor_username="supervisor",
            supervisor_password="correct horse battery staple",
        )


def test_settings_allow_explicit_demo_with_configured_sensor() -> None:
    settings = Settings(
        heat_emulate=True,
        env_sensor_device_id="env-sensor-01",
        env_sensor_ingest_token="device-secret-token",
    )
    assert settings.heat_emulate
    assert settings.env_sensor_device_id == "env-sensor-01"


@pytest.mark.parametrize(
    "values",
    [
        {"heat_demo_risk": "safe"},
        {"heat_demo_temperature_c": float("nan")},
        {"heat_demo_temperature_c": float("inf")},
        {"heat_demo_temperature_c": -41},
        {"heat_demo_temperature_c": 61},
        {"heat_demo_humidity_percent": -1},
        {"heat_demo_humidity_percent": 101},
        {"heat_demo_humidity_percent": float("nan")},
    ],
)
def test_invalid_demo_values_are_rejected(values: dict) -> None:
    with pytest.raises(ValidationError):
        Settings(heat_emulate=True, **values)


@pytest.mark.parametrize(
    "values",
    [
        {"heat_demo_risk": "high"},
        {"heat_demo_temperature_c": 0},
        {"heat_demo_humidity_percent": 0},
    ],
)
def test_demo_values_require_explicit_emulation(values: dict) -> None:
    with pytest.raises(ValidationError, match="require HEAT_EMULATE"):
        Settings(**values)


@pytest.mark.parametrize("flags", [{"heat_emulate": True}, {"demo_mode": True}])
def test_demo_runtime_isolation_and_notification_suppression(tmp_path: Path, flags: dict) -> None:
    settings = Settings(
        data_dir=tmp_path,
        ntfy_endpoint="https://notify.example/private-topic",
        ntfy_token="test-only-token",
        **flags,
    )
    assert settings.ntfy_endpoint is None
    assert settings.ntfy_token is None
    runtime = settings.for_runtime()
    assert runtime.data_dir == tmp_path / "demo"
    assert runtime.site_id.startswith("demo-")
    assert runtime.for_runtime().data_dir == runtime.data_dir
    assert settings.for_runtime(preserve_data_dir=True).data_dir == tmp_path
