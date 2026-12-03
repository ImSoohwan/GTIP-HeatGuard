"""Time source.

Internally HeatGuard measures durations in monotonic seconds (immune to wall-clock jumps).
Anything that leaves the process (scores, detections, health) carries a UTC ``datetime``.
A :class:`Clock` provides both and converts between them.
"""

import time
from datetime import UTC, datetime, timedelta
from typing import Protocol


class Clock(Protocol):
    def monotonic(self) -> float:
        """Seconds from an arbitrary fixed origin; only differences are meaningful."""
        ...

    def to_utc(self, monotonic_s: float) -> datetime:
        """UTC time that corresponds to a value returned by :meth:`monotonic`."""
        ...

    def utc_now(self) -> datetime: ...


class SystemClock:
    """Real clock. UTC conversion is anchored once at construction."""

    def __init__(self) -> None:
        self._mono0 = time.monotonic()
        self._utc0 = datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()

    def to_utc(self, monotonic_s: float) -> datetime:
        return self._utc0 + timedelta(seconds=monotonic_s - self._mono0)

    def utc_now(self) -> datetime:
        return self.to_utc(self.monotonic())


class FakeClock:
    """Manually driven clock for tests and deterministic offline processing."""

    def __init__(
        self, start_utc: datetime = datetime(2026, 1, 1, tzinfo=UTC), start_s: float = 0.0
    ) -> None:
        if start_utc.tzinfo is None:
            raise ValueError("start_utc must be timezone-aware")
        self._utc0 = start_utc
        self._mono0 = start_s
        self._now = start_s

    def monotonic(self) -> float:
        return self._now

    def to_utc(self, monotonic_s: float) -> datetime:
        return self._utc0 + timedelta(seconds=monotonic_s - self._mono0)

    def utc_now(self) -> datetime:
        return self.to_utc(self._now)

    def advance(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("a clock cannot go backwards")
        self._now += seconds

    def set(self, monotonic_s: float) -> None:
        if monotonic_s < self._now:
            raise ValueError("a clock cannot go backwards")
        self._now = monotonic_s
