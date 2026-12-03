from datetime import UTC, datetime, timedelta

import pytest

from heatguard_core import FakeClock, SystemClock


def test_fake_clock_advances_and_converts() -> None:
    start = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)
    clock = FakeClock(start)
    clock.advance(1.5)
    assert clock.monotonic() == 1.5
    assert clock.utc_now() == start + timedelta(seconds=1.5)
    assert clock.to_utc(10.0) == start + timedelta(seconds=10)


def test_fake_clock_never_goes_backwards() -> None:
    clock = FakeClock(start_s=5.0)
    with pytest.raises(ValueError):
        clock.set(4.0)
    with pytest.raises(ValueError):
        clock.advance(-1)


def test_fake_clock_requires_aware_start() -> None:
    with pytest.raises(ValueError):
        FakeClock(datetime(2026, 1, 1))


def test_system_clock_is_utc_and_consistent() -> None:
    clock = SystemClock()
    t = clock.monotonic()
    utc = clock.to_utc(t)
    assert utc.tzinfo is UTC
    assert clock.to_utc(t + 2.0) - utc == timedelta(seconds=2)
