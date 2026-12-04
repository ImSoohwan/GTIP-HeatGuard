from pathlib import Path
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

CameraPath = Annotated[str, Field(min_length=1, max_length=128)]
RetentionDays = Annotated[int, Field(ge=1, le=7)]
SiteId = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-z0-9-]+$")]
SupervisorPassword = Annotated[SecretStr, Field(min_length=16)]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", frozen=True)

    data_dir: Path = Path("./var")
    mediamtx_api_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:9997/v3/paths/list")
    site_id: SiteId = "site-01"
    camera_path: CameraPath = "camera-01"
    snapshot_retention_days: RetentionDays = 7
    worker_stale_after_seconds: Annotated[float, Field(gt=0, le=300)] = 5.0
    site_environment: Literal["indoor", "outdoor"] = "indoor"
    site_latitude: Annotated[float, Field(ge=-90, le=90)] | None = None
    site_longitude: Annotated[float, Field(ge=-180, le=180)] | None = None
    weather_max_age_minutes: Annotated[int, Field(ge=5, le=120)] = 30
    weather_fallback_enabled: bool = True
    measured_wbgt_path: Path | None = None
    measured_wbgt_max_age_minutes: Annotated[int, Field(ge=1, le=30)] = 5
    measured_wbgt_calibration_max_age_days: Annotated[int, Field(ge=1, le=730)] = 365
    heat_emulate: bool = False
    heat_simulation: bool = False
    demo_mode: bool = False
    heat_demo_risk: Literal["caution", "high", "unknown"] | None = None
    heat_demo_temperature_c: Annotated[float, Field(ge=-40, le=60, allow_inf_nan=False)] | None = (
        None
    )
    heat_demo_humidity_percent: (
        Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)] | None
    ) = None
    env_sensor_device_id: SiteId | None = None
    env_sensor_ingest_token: SecretStr | None = None
    env_sensor_max_age_minutes: Annotated[int, Field(ge=1, le=30)] = 5
    mediamtx_webrtc_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:8889")
    mtx_reader_user: CameraPath | None = None
    mtx_reader_password: SecretStr | None = None
    workload_camera_enabled: bool = False
    heat_workload: Literal["light", "moderate", "heavy", "very_heavy"] = "moderate"
    heat_acclimatization: Literal["acclimatized", "unacclimatized"] = "unacclimatized"
    heat_clothing: Literal[
        "work_clothes",
        "sms_coveralls",
        "polyolefin_coveralls",
        "double_layer_cloth",
        "vapor_barrier_coveralls",
    ] = "work_clothes"
    ntfy_endpoint: AnyHttpUrl | None = None
    ntfy_token: SecretStr | None = None
    notification_poll_seconds: Annotated[float, Field(gt=0, le=60)] = 1.0
    session_cookie_secure: bool = False
    supervisor_username: CameraPath
    supervisor_password: SupervisorPassword

    @property
    def _is_scenario_directory(self) -> bool:
        return self.data_dir.parent.name == "demo" and self.data_dir.name in {"indoor", "outdoor"}

    @property
    def is_demo(self) -> bool:
        return (
            self.demo_mode
            or self.heat_emulate
            or self.heat_simulation
            or self.data_dir.name == "demo"
            or self._is_scenario_directory
        )

    def for_runtime(self, *, preserve_data_dir: bool = False) -> "Settings":
        if self.heat_simulation:
            if self._is_scenario_directory:
                demo = self.data_dir.parent
            else:
                demo = self.data_dir if self.data_dir.name == "demo" else self.data_dir / "demo"
            return self.model_copy(
                update={
                    "data_dir": demo / self.site_environment,
                    "site_id": f"demo-{self.site_environment}",
                    "ntfy_endpoint": None,
                    "ntfy_token": None,
                    "weather_fallback_enabled": False,
                }
            )
        if not self.is_demo:
            return self
        directory = (
            self.data_dir
            if preserve_data_dir or self.data_dir.name == "demo" or self._is_scenario_directory
            else self.data_dir / "demo"
        )
        return self.model_copy(
            update={
                "data_dir": directory,
                "site_id": "demo-video" if not self.heat_emulate else "demo-heat",
                "ntfy_endpoint": None,
                "ntfy_token": None,
            }
        )

    @model_validator(mode="after")
    def validate_notification_provider(self) -> "Settings":
        if self.mediamtx_webrtc_url.host not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("MediaMTX WebRTC endpoint must be loopback-only")
        if (self.mtx_reader_user is None) != (self.mtx_reader_password is None):
            raise ValueError("MediaMTX reader username and password must be configured together")
        if (self.env_sensor_device_id is None) != (self.env_sensor_ingest_token is None):
            raise ValueError("environment sensor device id and ingest token must be set together")
        if self.heat_emulate and self.heat_simulation:
            raise ValueError("forced heat demo and hardware simulation are mutually exclusive")
        if not self.heat_emulate and any(
            value is not None
            for value in (
                self.heat_demo_risk,
                self.heat_demo_temperature_c,
                self.heat_demo_humidity_percent,
            )
        ):
            raise ValueError("heat demo values require HEAT_EMULATE=true")
        if (self.site_latitude is None) != (self.site_longitude is None):
            raise ValueError("site requires latitude and longitude together")
        if self.is_demo:
            object.__setattr__(self, "ntfy_endpoint", None)
            object.__setattr__(self, "ntfy_token", None)
        if self.ntfy_endpoint is None:
            return self
        loopback_hosts = {"localhost", "127.0.0.1", "::1"}
        is_loopback = self.ntfy_endpoint.host in loopback_hosts
        if not is_loopback and self.ntfy_endpoint.scheme != "https":
            raise ValueError("remote ntfy endpoint must use HTTPS")
        if not is_loopback and self.ntfy_token is None:
            raise ValueError("remote ntfy endpoint requires an access token")
        return self
