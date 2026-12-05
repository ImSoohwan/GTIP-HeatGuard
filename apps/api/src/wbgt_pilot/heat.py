import asyncio
import json
import math
import sqlite3
import threading
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Literal

import numpy as np
import thermofeel

from wbgt_pilot.simulated_hardware import SCENARIOS, SimulatedHardware
from wbgt_pilot.weather import OpenMeteoClient, WeatherObservation, WeatherUnavailableError
from wbgt_pilot.workload import WorkloadObservation, WorkloadStore

MODEL_VERSION = "liljegren-thermofeel-2.2.0"
RULE_VERSION = "osha-simplified-2026-raise-only-v1"


class Workload(StrEnum):
    LIGHT = "light"
    MODERATE = "moderate"
    HEAVY = "heavy"
    VERY_HEAVY = "very_heavy"


class Acclimatization(StrEnum):
    ACCLIMATIZED = "acclimatized"
    UNACCLIMATIZED = "unacclimatized"


class Clothing(StrEnum):
    WORK_CLOTHES = "work_clothes"
    SMS_COVERALLS = "sms_coveralls"
    POLYOLEFIN_COVERALLS = "polyolefin_coveralls"
    DOUBLE_LAYER_CLOTH = "double_layer_cloth"
    VAPOR_BARRIER_COVERALLS = "vapor_barrier_coveralls"


class RiskLevel(StrEnum):
    UNKNOWN = "unknown"
    CAUTION = "caution"
    HIGH = "high"


@dataclass(frozen=True, slots=True)
class HeatPolicy:
    workload: Workload
    acclimatization: Acclimatization
    clothing: Clothing

    @property
    def action_limit_c(self) -> float:
        thresholds = {
            Acclimatization.UNACCLIMATIZED: {
                Workload.LIGHT: 28.0,
                Workload.MODERATE: 25.0,
                Workload.HEAVY: 23.0,
                Workload.VERY_HEAVY: 21.0,
            },
            Acclimatization.ACCLIMATIZED: {
                Workload.LIGHT: 30.0,
                Workload.MODERATE: 28.0,
                Workload.HEAVY: 26.0,
                Workload.VERY_HEAVY: 25.0,
            },
        }
        clothing_adjustment = {
            Clothing.WORK_CLOTHES: 0.0,
            Clothing.SMS_COVERALLS: 0.5,
            Clothing.POLYOLEFIN_COVERALLS: 1.0,
            Clothing.DOUBLE_LAYER_CLOTH: 3.0,
            Clothing.VAPOR_BARRIER_COVERALLS: 11.0,
        }[self.clothing]
        return thresholds[self.acclimatization][self.workload] - clothing_adjustment


@dataclass(frozen=True, slots=True)
class HeatSample:
    observation: WeatherObservation
    estimated_wbgt_c: float


@dataclass(frozen=True, slots=True)
class HeatMetric:
    value: float
    source: str
    observed_at: datetime
    contributes_to_wbgt: bool


@dataclass(frozen=True, slots=True)
class WorkloadAssessment:
    configured: Workload
    effective: Workload
    source: Literal["configured", "camera", "simulated"]
    observation: WorkloadObservation | None = None


@dataclass(frozen=True, slots=True)
class HeatAssessment:
    status: str
    risk: RiskLevel
    reason: str
    evaluated_at: datetime
    observation: WeatherObservation | None = None
    measurement: "MeasuredWbgtObservation | None" = None
    estimated_wbgt_c: float | None = None
    weighted_wbgt_c: float | None = None
    weighting_coverage_minutes: float = 0.0
    action_limit_c: float | None = None
    model_version: str = MODEL_VERSION
    rule_version: str = RULE_VERSION
    estimate: bool = True
    uncertainty: str = "remote_weather_not_colocated_or_calibrated"
    controls: str = "maximum_predefined_controls_or_manual_measurement"
    environment: str = "outdoor"
    simulated: bool = False
    risk_overridden: bool = False
    assessment_source: str = "unavailable"
    warnings: tuple[str, ...] = ()
    metrics: dict[str, HeatMetric] = field(default_factory=dict)
    source_id: str = "weather-estimate"
    observed_at: datetime | None = None
    workload: WorkloadAssessment | None = None


@dataclass(frozen=True, slots=True)
class MeasuredWbgtObservation:
    observed_at: datetime
    natural_wet_bulb_c: float
    globe_temperature_c: float
    dry_bulb_c: float
    source_id: str = "colocated-sensor"
    calibrated_at: datetime | None = None
    relative_humidity_percent: float | None = None

    @property
    def wbgt_c(self) -> float:
        return self.wbgt_for("outdoor")

    def wbgt_for(self, environment: str) -> float:
        if environment == "indoor":
            return 0.7 * self.natural_wet_bulb_c + 0.3 * self.globe_temperature_c
        return (
            0.7 * self.natural_wet_bulb_c + 0.2 * self.globe_temperature_c + 0.1 * self.dry_bulb_c
        )


@dataclass(frozen=True, slots=True)
class ThermalVisibleObservation:
    observed_at: datetime
    thermal_source_id: str
    visible_source_id: str
    relative_signal: float


class HeatStore:
    def __init__(self, data_dir: Path) -> None:
        data_dir.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(data_dir / "heat.sqlite3", check_same_thread=False)
        self._lock = threading.Lock()
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA busy_timeout=5000")
        with self._connection:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS heat_samples (
                    observed_at TEXT PRIMARY KEY,
                    fetched_at TEXT NOT NULL,
                    source TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    temperature_c REAL NOT NULL,
                    relative_humidity_percent REAL NOT NULL,
                    surface_pressure_hpa REAL NOT NULL,
                    wind_speed_m_s REAL NOT NULL,
                    shortwave_radiation_w_m2 REAL NOT NULL,
                    direct_radiation_w_m2 REAL NOT NULL,
                    direct_normal_irradiance_w_m2 REAL NOT NULL,
                    estimated_wbgt_c REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS weather_cache (
                    location TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS scoped_heat_samples (
                    scope TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    wbgt REAL NOT NULL,
                    PRIMARY KEY (scope, observed_at)
                );
                CREATE TABLE IF NOT EXISTS heat_state (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    risk TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def save(self, sample: HeatSample) -> None:
        observation = sample.observation
        with self._lock, self._connection:
            self._connection.execute(
                "DELETE FROM heat_samples WHERE observed_at < ?",
                ((observation.fetched_at - timedelta(days=7)).isoformat(),),
            )
            self._connection.execute(
                """
                INSERT OR REPLACE INTO heat_samples VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    observation.observed_at.isoformat(),
                    observation.fetched_at.isoformat(),
                    observation.source,
                    observation.latitude,
                    observation.longitude,
                    observation.temperature_c,
                    observation.relative_humidity_percent,
                    observation.surface_pressure_hpa,
                    observation.wind_speed_m_s,
                    observation.shortwave_radiation_w_m2,
                    observation.direct_radiation_w_m2,
                    observation.direct_normal_irradiance_w_m2,
                    sample.estimated_wbgt_c,
                ),
            )

    def recent(self, since: datetime) -> list[HeatSample]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM heat_samples WHERE observed_at >= ? ORDER BY observed_at",
                (since.isoformat(),),
            ).fetchall()
        return [self._sample_from_row(row) for row in rows]

    def latest(self) -> HeatSample | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM heat_samples ORDER BY observed_at DESC LIMIT 1"
            ).fetchone()
        return self._sample_from_row(row) if row is not None else None

    @staticmethod
    def _encode_weather(observation: WeatherObservation) -> str:
        return json.dumps(asdict(observation), default=lambda value: value.isoformat())

    @staticmethod
    def _decode_weather(payload: str) -> WeatherObservation:
        values = json.loads(payload)
        for key in ("observed_at", "fetched_at"):
            values[key] = datetime.fromisoformat(values[key])
        return WeatherObservation(**values)

    def cached_weather(self, location: str) -> WeatherObservation | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM weather_cache WHERE location = ?", (location,)
            ).fetchone()
        return self._decode_weather(row[0]) if row else None

    def cache_weather(self, location: str, observation: WeatherObservation) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT OR REPLACE INTO weather_cache VALUES (?, ?)",
                (location, self._encode_weather(observation)),
            )

    def scoped_samples(self, scope: str, sample: HeatSample, now: datetime) -> list[HeatSample]:
        with self._lock, self._connection:
            self._connection.execute(
                "DELETE FROM scoped_heat_samples WHERE observed_at < ?",
                ((now - timedelta(days=7)).isoformat(),),
            )
            self._connection.execute(
                "INSERT OR REPLACE INTO scoped_heat_samples VALUES (?, ?, ?, ?)",
                (
                    scope,
                    sample.observation.observed_at.isoformat(),
                    self._encode_weather(sample.observation),
                    sample.estimated_wbgt_c,
                ),
            )
            rows = self._connection.execute(
                "SELECT payload, wbgt FROM scoped_heat_samples "
                "WHERE scope = ? AND observed_at >= ? ORDER BY observed_at",
                (scope, (now - timedelta(minutes=60)).isoformat()),
            ).fetchall()
        return [HeatSample(self._decode_weather(row[0]), row[1]) for row in rows]

    def risk(self) -> RiskLevel | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT risk FROM heat_state WHERE singleton = 1"
            ).fetchone()
        return RiskLevel(row[0]) if row is not None else None

    def set_risk(self, risk: RiskLevel, updated_at: datetime) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                """
                INSERT INTO heat_state (singleton, risk, updated_at) VALUES (1, ?, ?)
                ON CONFLICT(singleton) DO UPDATE SET risk = excluded.risk,
                    updated_at = excluded.updated_at
                """,
                (risk, updated_at.isoformat()),
            )

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    @staticmethod
    def _sample_from_row(row: tuple) -> HeatSample:
        observation = WeatherObservation(
            source=row[2],
            observed_at=datetime.fromisoformat(row[0]),
            fetched_at=datetime.fromisoformat(row[1]),
            latitude=row[3],
            longitude=row[4],
            temperature_c=row[5],
            relative_humidity_percent=row[6],
            surface_pressure_hpa=row[7],
            wind_speed_m_s=row[8],
            shortwave_radiation_w_m2=row[9],
            direct_radiation_w_m2=row[10],
            direct_normal_irradiance_w_m2=row[11],
        )
        return HeatSample(observation=observation, estimated_wbgt_c=row[12])


class HeatScreeningService:
    def __init__(
        self,
        weather: OpenMeteoClient,
        store: HeatStore,
        *,
        environment: str,
        latitude: float | None,
        longitude: float | None,
        max_age: timedelta,
        policy: HeatPolicy,
        measured_reader=None,
        env_reader=None,
        emulate: bool = False,
        simulate_hardware: bool = False,
        demo_risk: RiskLevel = RiskLevel.CAUTION,
        demo_temperature_c: float = 30.0,
        demo_humidity_percent: float = 60.0,
        weather_fallback_enabled: bool = True,
        workload_store: WorkloadStore | None = None,
        workload_camera: str = "camera-01",
        workload_max_age: timedelta = timedelta(seconds=5),
    ) -> None:
        self._weather = weather
        self._store = store
        self._environment = environment
        self._latitude = latitude
        self._longitude = longitude
        self._max_age = max_age
        self._policy = policy
        self._workload_store = workload_store
        self._workload_camera = workload_camera
        self._workload_max_age = workload_max_age
        self._measured_reader = measured_reader
        self._env_reader = env_reader
        self._emulate = emulate
        self._simulation = SCENARIOS[environment] if simulate_hardware else None
        self._demo_risk = demo_risk
        self._demo_temperature = demo_temperature_c
        self._demo_humidity = demo_humidity_percent
        self._weather_enabled = weather_fallback_enabled
        self._weather_lock = asyncio.Lock()
        self._retry_at: datetime | None = None
        self._weather_error: str | None = None
        self._demo_started_at = datetime.now(UTC)

    async def _weather_input(self, now: datetime) -> tuple[WeatherObservation | None, list[str]]:
        if not self._weather_enabled:
            return None, ["weather_fallback_disabled"]
        if self._latitude is None or self._longitude is None:
            return None, ["site_coordinates_required"]
        location = f"{self._latitude}:{self._longitude}"
        async with self._weather_lock:
            cached = self._store.cached_weather(location)
            fresh = cached is not None and timedelta(0) <= now - cached.observed_at <= self._max_age
            recently_fetched = cached is not None and (
                timedelta(0) <= now - cached.fetched_at < timedelta(minutes=5)
            )
            if fresh and recently_fetched and self._weather_error is None:
                return cached, []
            if self._retry_at is not None and now < self._retry_at:
                return (cached if fresh else None), [self._weather_error or "weather_unavailable"]
            try:
                observation = await self._weather.current(self._latitude, self._longitude, now)
                if not timedelta(0) <= now - observation.observed_at <= self._max_age:
                    raise WeatherUnavailableError("weather_stale")
            except WeatherUnavailableError as exc:
                self._weather_error = (
                    "weather_stale" if str(exc) == "weather_stale" else "weather_unavailable"
                )
                self._retry_at = now + timedelta(minutes=1)
                return (cached if fresh else None), [self._weather_error]
            self._weather_error = None
            self._retry_at = None
            self._store.cache_weather(location, observation)
            return observation, []

    def _resolve_workload(self, now: datetime) -> tuple[HeatPolicy, WorkloadAssessment, list[str]]:
        configured = self._policy.workload
        observation = None
        warnings: list[str] = []
        if self._workload_store is not None and not self._emulate:
            observation = self._workload_store.current(
                self._workload_camera, now, self._workload_max_age
            )
            if observation is None:
                warnings.append("camera_workload_unavailable_or_stale")
        source: Literal["camera", "simulated"] = "camera"
        if observation is None and self._simulation is not None:
            source = "simulated"
            observation = WorkloadObservation(
                self._simulation.source_id,
                now,
                "simulated-workload-v1",
                self._simulation.workload_score,
            )
        if observation is None:
            return self._policy, WorkloadAssessment(configured, configured, "configured"), warnings
        observed_policy = replace(self._policy, workload=Workload(observation.level))
        policy = (
            observed_policy
            if observed_policy.action_limit_c < self._policy.action_limit_c
            else self._policy
        )
        workload = WorkloadAssessment(configured, policy.workload, source, observation)
        return policy, workload, warnings

    async def screen(self, now: datetime | None = None) -> HeatAssessment:
        evaluated_at = (now or datetime.now(UTC)).astimezone(UTC)
        policy, workload, warnings = self._resolve_workload(evaluated_at)
        if self._emulate:
            return replace(
                emulated_assessment(
                    policy,
                    evaluated_at,
                    self._demo_risk,
                    self._demo_temperature,
                    self._demo_humidity,
                ),
                environment=self._environment,
                observed_at=self._demo_started_at,
                workload=workload,
            )

        if self._simulation is not None:
            return replace(
                assess_simulation(self._simulation, policy, evaluated_at),
                workload=workload,
                warnings=(*warnings, "simulated_values_not_for_safety_decisions"),
            )

        measured = None
        local = None
        if self._measured_reader is not None:
            try:
                measured = self._measured_reader.current(evaluated_at)
            except RuntimeError as exc:
                warnings.extend(("measured_wbgt_unavailable_or_stale", str(exc)))
        if self._env_reader is not None:
            try:
                local = self._env_reader.telemetry(evaluated_at)
            except RuntimeError:
                warnings.append("env_sensor_unavailable_or_stale")
        weather, weather_warnings = await self._weather_input(evaluated_at)
        warnings.extend(weather_warnings)
        metrics: dict[str, HeatMetric] = {}
        if weather is not None:
            metrics = {
                "temperature_c": HeatMetric(
                    weather.temperature_c, "open-meteo", weather.observed_at, measured is None
                ),
                "relative_humidity_percent": HeatMetric(
                    weather.relative_humidity_percent,
                    "open-meteo",
                    weather.observed_at,
                    measured is None,
                ),
                "wind_speed_m_s": HeatMetric(
                    weather.wind_speed_m_s,
                    "open-meteo-outdoor",
                    weather.observed_at,
                    measured is None and self._environment == "outdoor",
                ),
            }
        if local is not None:
            metrics.update(
                {
                    "temperature_c": HeatMetric(
                        local.temperature_c, local.device_id, local.observed_at, measured is None
                    ),
                    "relative_humidity_percent": HeatMetric(
                        local.relative_humidity_percent,
                        local.device_id,
                        local.observed_at,
                        measured is None,
                    ),
                }
            )
        if measured is not None:
            metrics["temperature_c"] = HeatMetric(
                measured.dry_bulb_c,
                measured.source_id,
                measured.observed_at,
                self._environment == "outdoor",
            )
            if measured.relative_humidity_percent is not None:
                metrics["relative_humidity_percent"] = HeatMetric(
                    measured.relative_humidity_percent,
                    measured.source_id,
                    measured.observed_at,
                    False,
                )
            assessment = assess_measured(
                measured,
                policy,
                self._store.risk(),
                environment=self._environment,
            )
        elif self._environment == "indoor" and local is not None:
            try:
                wet_bulb = estimate_wet_bulb_c(local.temperature_c, local.relative_humidity_percent)
            except ValueError:
                assessment = unknown_assessment("env_sensor_outside_model_envelope", evaluated_at)
                warnings.append(assessment.reason)
            else:
                observation = MeasuredWbgtObservation(
                    local.observed_at,
                    wet_bulb,
                    local.temperature_c,
                    local.temperature_c,
                    source_id=local.device_id,
                    relative_humidity_percent=local.relative_humidity_percent,
                )
                assessment = assess_env_sensor(observation, policy, self._store.risk())
        elif weather is not None:
            effective = weather
            if local is not None:
                effective = replace(
                    weather,
                    temperature_c=local.temperature_c,
                    relative_humidity_percent=local.relative_humidity_percent,
                    observed_at=local.observed_at,
                )
            try:
                value = (
                    0.7
                    * estimate_wet_bulb_c(
                        effective.temperature_c, effective.relative_humidity_percent
                    )
                    + 0.3 * effective.temperature_c
                    if self._environment == "indoor"
                    else estimate_wbgt(effective)
                )
            except ValueError:
                assessment = unknown_assessment("weather_outside_model_envelope", evaluated_at)
            else:
                mode = (
                    "indoor_weather_proxy"
                    if self._environment == "indoor"
                    else "mixed_weather_estimate"
                    if local is not None
                    else "weather_estimate"
                )
                model_version = (
                    "indoor-stull-weather-proxy-v1"
                    if self._environment == "indoor"
                    else MODEL_VERSION
                )
                scope = (
                    f"{self._environment}:{self._latitude}:{self._longitude}:{mode}:"
                    f"{local.device_id if local else 'remote'}:{model_version}"
                )
                sample = HeatSample(effective, value)
                samples = self._store.scoped_samples(scope, sample, evaluated_at)
                assessment = replace(
                    assess_estimate(sample, samples, policy, self._store.risk(), evaluated_at),
                    assessment_source=mode,
                    model_version=model_version,
                    source_id="indoor-weather-proxy"
                    if self._environment == "indoor"
                    else "weather-estimate",
                    observed_at=min(effective.observed_at, weather.observed_at),
                )
                if self._environment == "indoor":
                    warnings.append("outdoor_weather_proxy_not_indoor_measurement")
                    assessment = replace(
                        assessment,
                        uncertainty="outdoor_weather_proxy_globe_assumed_air_no_indoor_radiant_load_data",
                        controls="obtain_indoor_measurement_and_follow_maximum_predefined_controls",
                    )
        else:
            assessment = unknown_assessment(weather_warnings[0], evaluated_at)

        if assessment.status == "available":
            self._store.set_risk(assessment.risk, evaluated_at)
        else:
            metrics = {
                key: replace(metric, contributes_to_wbgt=False) for key, metric in metrics.items()
            }
        return replace(
            assessment,
            evaluated_at=evaluated_at,
            environment=self._environment,
            observation=weather,
            metrics=metrics,
            warnings=tuple(warnings),
            workload=workload,
        )


def estimate_wet_bulb_c(temperature_c: float, relative_humidity_percent: float) -> float:
    # Stull (2011) empirical fit of natural wet-bulb temperature from air
    # temperature and relative humidity; valid for -20..50 C and 5..99 % RH.
    if not (-20.0 <= temperature_c <= 50.0):
        raise ValueError("temperature outside wet-bulb model envelope")
    if not (5.0 <= relative_humidity_percent <= 99.0):
        raise ValueError("relative humidity outside wet-bulb model envelope")
    rh = relative_humidity_percent
    return (
        temperature_c * math.atan(0.151977 * math.sqrt(rh + 8.313659))
        + math.atan(temperature_c + rh)
        - math.atan(rh - 1.676331)
        + 0.00391838 * rh**1.5 * math.atan(0.023101 * rh)
        - 4.686035
    )


def estimate_wbgt(observation: WeatherObservation) -> float:
    value_kelvin = thermofeel.calculate_wbgt_liljegren(
        observation.temperature_c + 273.15,
        observation.relative_humidity_percent,
        observation.surface_pressure_hpa,
        observation.wind_speed_m_s,
        observation.shortwave_radiation_w_m2,
        observation.direct_fraction,
        observation.cosine_solar_zenith,
    )
    value_celsius = float(np.asarray(value_kelvin)) - 273.15
    if not np.isfinite(value_celsius):
        raise ValueError("WBGT model did not converge")
    return value_celsius


def weighted_average(samples: list[HeatSample], window_start: datetime, now: datetime) -> float:
    ordered = sorted(
        (sample for sample in samples if window_start <= sample.observation.observed_at <= now),
        key=lambda sample: sample.observation.observed_at,
    )
    if not ordered:
        raise ValueError("no samples in weighting window")
    if len(ordered) == 1:
        return ordered[0].estimated_wbgt_c
    weighted_sum = 0.0
    total_seconds = 0.0
    for index, sample in enumerate(ordered):
        end = ordered[index + 1].observation.observed_at if index + 1 < len(ordered) else now
        seconds = max(0.0, (end - sample.observation.observed_at).total_seconds())
        weighted_sum += sample.estimated_wbgt_c * seconds
        total_seconds += seconds
    if total_seconds == 0:
        return ordered[-1].estimated_wbgt_c
    return weighted_sum / total_seconds


def assess_estimate(
    sample: HeatSample,
    samples: list[HeatSample],
    policy: HeatPolicy,
    previous_risk: RiskLevel | None,
    now: datetime,
) -> HeatAssessment:
    in_window = [
        item
        for item in samples
        if now - timedelta(minutes=60) <= item.observation.observed_at <= now
    ]
    average = weighted_average(in_window, now - timedelta(minutes=60), now) if in_window else None
    earliest = min((item.observation.observed_at for item in in_window), default=now)
    coverage_minutes = min(60.0, max(0.0, (now - earliest).total_seconds() / 60))
    effective = (
        max(sample.estimated_wbgt_c, average) if average is not None else sample.estimated_wbgt_c
    )
    calculated_risk = RiskLevel.HIGH if effective >= policy.action_limit_c else RiskLevel.CAUTION
    risk = RiskLevel.HIGH if previous_risk is RiskLevel.HIGH else calculated_risk
    reason = (
        "estimated_action_limit_reached"
        if risk is RiskLevel.HIGH
        else "estimated_below_action_limit"
    )
    return HeatAssessment(
        status="available",
        risk=risk,
        reason=reason,
        evaluated_at=now.astimezone(UTC),
        observation=sample.observation,
        estimated_wbgt_c=sample.estimated_wbgt_c,
        weighted_wbgt_c=average,
        weighting_coverage_minutes=coverage_minutes,
        action_limit_c=policy.action_limit_c,
    )


def unknown_assessment(reason: str, now: datetime) -> HeatAssessment:
    return HeatAssessment(
        status="unknown",
        risk=RiskLevel.UNKNOWN,
        reason=reason,
        evaluated_at=now.astimezone(UTC),
    )


def emulated_assessment(
    policy: HeatPolicy,
    now: datetime,
    risk: RiskLevel = RiskLevel.CAUTION,
    temperature_c: float = 30.0,
    humidity_percent: float = 60.0,
) -> HeatAssessment:
    value = (
        None
        if risk is RiskLevel.UNKNOWN
        else policy.action_limit_c + (2.0 if risk is RiskLevel.HIGH else -2.0)
    )
    return HeatAssessment(
        status="unknown" if risk is RiskLevel.UNKNOWN else "available",
        risk=risk,
        reason="emulated_demo_data",
        evaluated_at=now.astimezone(UTC),
        estimated_wbgt_c=value,
        action_limit_c=policy.action_limit_c,
        model_version="forced-heat-demo-v1",
        rule_version="forced-heat-demo-v1",
        uncertainty="synthetic_wbgt_and_forced_risk_not_calculated_from_temperature_humidity",
        controls="demo_only_not_for_safety_decisions",
        simulated=True,
        risk_overridden=True,
        assessment_source="demo",
        source_id="demo-heat",
        observed_at=now,
        warnings=("simulated_values_not_for_safety_decisions",),
        metrics={
            "temperature_c": HeatMetric(temperature_c, "demo", now, False),
            "relative_humidity_percent": HeatMetric(humidity_percent, "demo", now, False),
        },
    )


def assess_simulation(
    hardware: SimulatedHardware, policy: HeatPolicy, now: datetime
) -> HeatAssessment:
    metrics = {
        "temperature_c": HeatMetric(hardware.temperature_c, hardware.source_id, now, True),
        "relative_humidity_percent": HeatMetric(
            hardware.humidity_percent, hardware.source_id, now, True
        ),
    }
    if hardware.environment == "indoor":
        wet_bulb = estimate_wet_bulb_c(hardware.temperature_c, hardware.humidity_percent)
        synthetic_input = MeasuredWbgtObservation(
            now,
            wet_bulb,
            hardware.temperature_c,
            hardware.temperature_c,
            source_id=hardware.source_id,
        )
        assessment = replace(
            assess_env_sensor(synthetic_input, policy, None),
            measurement=None,
            weighted_wbgt_c=None,
            weighting_coverage_minutes=0,
        )
    else:
        weather = hardware.outdoor_weather(now)
        sample = HeatSample(weather, estimate_wbgt(weather))
        assessment = assess_estimate(sample, [], policy, None, now)
        metrics["wind_speed_m_s"] = HeatMetric(
            weather.wind_speed_m_s, hardware.source_id, now, True
        )
    thermal_source = f"{hardware.source_id}-ir"
    surface = hardware.infrared_surface_c()
    metrics["infrared_surface_c"] = HeatMetric(surface, thermal_source, now, False)
    metrics["infrared_delta_c"] = HeatMetric(
        surface - hardware.temperature_c, thermal_source, now, False
    )
    return replace(
        assessment,
        environment=hardware.environment,
        simulated=True,
        assessment_source="simulation",
        source_id=hardware.source_id,
        observed_at=now,
        uncertainty="synthetic_hardware_inputs",
        controls="demo_only_not_for_safety_decisions",
        metrics=metrics,
    )


def assess_env_sensor(
    observation: MeasuredWbgtObservation,
    policy: HeatPolicy,
    previous_risk: RiskLevel | None,
    *,
    hysteresis_c: float = 1.0,
) -> HeatAssessment:
    value = observation.wbgt_for("indoor")
    if previous_risk is RiskLevel.HIGH:
        risk = RiskLevel.CAUTION if value < policy.action_limit_c - hysteresis_c else RiskLevel.HIGH
    else:
        risk = RiskLevel.HIGH if value >= policy.action_limit_c else RiskLevel.CAUTION
    return HeatAssessment(
        status="available",
        risk=risk,
        reason=(
            "env_sensor_action_limit_reached" if risk is RiskLevel.HIGH else "env_sensor_caution"
        ),
        evaluated_at=observation.observed_at.astimezone(UTC),
        measurement=observation,
        estimated_wbgt_c=value,
        weighted_wbgt_c=value,
        weighting_coverage_minutes=60.0,
        action_limit_c=policy.action_limit_c,
        estimate=True,
        model_version="env-sensor-stull-wetbulb-v1",
        environment="indoor",
        assessment_source="local_estimate",
        source_id=observation.source_id,
        observed_at=observation.observed_at,
        uncertainty="wet_bulb_estimated_from_temperature_humidity_globe_assumed_air_temperature",
        controls="follow_approved_site_heat_plan",
    )


def assess_measured(
    observation: MeasuredWbgtObservation,
    policy: HeatPolicy,
    previous_risk: RiskLevel | None,
    *,
    hysteresis_c: float = 1.0,
    environment: str = "outdoor",
) -> HeatAssessment:
    value = observation.wbgt_for(environment)
    if previous_risk is RiskLevel.HIGH:
        risk = RiskLevel.CAUTION if value < policy.action_limit_c - hysteresis_c else RiskLevel.HIGH
    else:
        risk = RiskLevel.HIGH if value >= policy.action_limit_c else RiskLevel.CAUTION
    return HeatAssessment(
        status="available",
        risk=risk,
        reason="measured_action_limit_reached" if risk is RiskLevel.HIGH else "measured_caution",
        evaluated_at=observation.observed_at.astimezone(UTC),
        measurement=observation,
        estimated_wbgt_c=value,
        weighted_wbgt_c=value,
        weighting_coverage_minutes=60.0,
        action_limit_c=policy.action_limit_c,
        estimate=False,
        model_version=f"colocated-wbgt-sensor-{environment}-v2",
        environment=environment,
        assessment_source="calibrated_measurement",
        source_id=observation.source_id,
        observed_at=observation.observed_at,
        uncertainty="colocated_sensor_measurement_with_recorded_calibration",
        controls="follow_approved_site_heat_plan",
    )
