"""Deterministic dummy signals for layers whose hardware does not exist yet.

Used only when config selects ``source = "dummy"`` explicitly. Every value produced from a dummy
source is marked DUMMY (score status and ``SourceHealth.simulated``) and must never stand in for
a disconnected real sensor.

The signal is a slow sine wave plus noise. Phase, offset and noise depend only on the seed, the
key (e.g. a worker ID) and the whole second, so runs and tests are reproducible.
"""

import math
import zlib
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class DummySignal:
    base: float
    """Mean value."""
    amplitude: float = 0.0
    """Half the peak-to-peak swing of the sine wave."""
    period_s: float = 600.0
    noise: float = 0.0
    """Standard deviation of the per-second noise."""
    spread: float = 0.0
    """Per-key constant offset is drawn from [-spread, spread] (different workers differ)."""
    seed: int = 0

    def __post_init__(self) -> None:
        if self.period_s <= 0 or self.amplitude < 0 or self.noise < 0 or self.spread < 0:
            raise ValueError("period_s must be positive; amplitude, noise, spread non-negative")

    def value(self, t: float, key: str = "") -> float:
        key_hash = zlib.crc32(key.encode("utf-8"))
        per_key = np.random.default_rng([self.seed, key_hash])
        offset = per_key.uniform(-self.spread, self.spread) if self.spread else 0.0
        phase = per_key.uniform(0.0, 2.0 * math.pi)
        noise = 0.0
        if self.noise:
            second = math.floor(t)
            noise = np.random.default_rng([self.seed, key_hash, second & 0xFFFFFFFF]).normal(
                0.0, self.noise
            )
        wave = self.amplitude * math.sin(2.0 * math.pi * t / self.period_s + phase)
        return float(self.base + offset + wave + noise)
