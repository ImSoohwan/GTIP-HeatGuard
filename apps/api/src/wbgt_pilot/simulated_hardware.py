from dataclasses import dataclass
from datetime import datetime
from typing import Literal

import numpy as np

from wbgt_pilot.weather import WeatherObservation


@dataclass(frozen=True, slots=True)
class SimulatedHardware:
    environment: Literal["indoor", "outdoor"]
    temperature_c: float
    humidity_percent: float
    workload_score: float
    infrared_peak_c: float

    @property
    def source_id(self) -> str:
        return f"simulation-{self.environment}"

    def outdoor_weather(self, now: datetime) -> WeatherObservation:
        return WeatherObservation(
            source=self.source_id,
            observed_at=now,
            fetched_at=now,
            latitude=10.82,
            longitude=106.63,
            temperature_c=self.temperature_c,
            relative_humidity_percent=self.humidity_percent,
            surface_pressure_hpa=1000,
            wind_speed_m_s=2,
            shortwave_radiation_w_m2=800,
            direct_radiation_w_m2=600,
            direct_normal_irradiance_w_m2=750,
        )

    def infrared_frame(self) -> np.ndarray:
        """Preview the same array shape as a 32-by-24 infrared sensor."""
        rows, columns = np.mgrid[:24, :32]
        distance = ((rows - 7.5) / 3.0) ** 2 + ((columns - 15.5) / 3.0) ** 2
        return self.temperature_c + (self.infrared_peak_c - self.temperature_c) * np.exp(
            -distance / 2
        )

    def infrared_surface_c(self) -> float:
        # The synthetic target stays inside this small, fixed region of interest.
        return float(np.percentile(self.infrared_frame()[4:12, 12:20], 95))


SCENARIOS = {
    "indoor": SimulatedHardware("indoor", 27.5, 60.0, 0.12, 35.0),
    "outdoor": SimulatedHardware("outdoor", 35.0, 60.0, 0.24, 38.0),
}
