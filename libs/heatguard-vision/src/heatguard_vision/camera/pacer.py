"""Analysis-rate limiting: analyze at most ``rate_hz`` frames per second of frame time."""

from collections import deque


class RatePacer:
    """Accepts a frame if at least ~1/``rate_hz`` s of frame time passed since the last accepted
    one (5 % tolerance, as in the legacy app). Also measures the achieved rate."""

    def __init__(self, rate_hz: float, history: int = 18) -> None:
        if rate_hz <= 0:
            raise ValueError("rate_hz must be positive")
        self.rate_hz = rate_hz
        self._period = 1.0 / rate_hz
        self._last: float | None = None
        self._intervals: deque[float] = deque(maxlen=history)

    def accept(self, t: float) -> bool:
        if self._last is not None and t - self._last < self._period * 0.95:
            return False
        if self._last is not None:
            self._intervals.append(t - self._last)
        self._last = t
        return True

    @property
    def effective_hz(self) -> float:
        """Achieved analysis rate over the recent frames (0 until two frames were accepted)."""
        total = sum(self._intervals)
        return len(self._intervals) / total if total > 0 else 0.0
