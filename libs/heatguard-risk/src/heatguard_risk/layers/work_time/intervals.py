"""Set of time intervals already counted, so the same second is never counted twice.

Needed when one worker is seen by two cameras at once, and when pending time from before the
worker was identified is credited later.
"""

import bisect


class IntervalSet:
    """Disjoint ``[start, end]`` intervals sorted by start.

    Time mostly grows forward, so operations are close to O(log n).
    """

    def __init__(self) -> None:
        self._starts: list[float] = []
        self._ends: list[float] = []

    def __len__(self) -> int:
        return len(self._starts)

    @property
    def intervals(self) -> list[tuple[float, float]]:
        return list(zip(self._starts, self._ends, strict=True))

    @property
    def total(self) -> float:
        return sum(e - s for s, e in zip(self._starts, self._ends, strict=True))

    def uncovered(self, start: float, end: float) -> list[tuple[float, float]]:
        """Parts of ``[start, end]`` not in the set yet."""
        if end <= start:
            return []
        out: list[tuple[float, float]] = []
        cur = start
        i = max(0, bisect.bisect_right(self._starts, start) - 1)
        while i < len(self._starts) and self._starts[i] < end:
            a, b = self._starts[i], self._ends[i]
            if b > cur:
                if a > cur:
                    out.append((cur, min(a, end)))
                cur = max(cur, b)
                if cur >= end:
                    break
            i += 1
        if cur < end:
            out.append((cur, end))
        return out

    def add(self, start: float, end: float) -> None:
        if end <= start:
            return
        i = bisect.bisect_left(self._starts, start)
        if i > 0 and self._ends[i - 1] >= start:  # touches or overlaps the left neighbor
            i -= 1
            start = self._starts[i]
            end = max(end, self._ends[i])
            del self._starts[i], self._ends[i]
        while i < len(self._starts) and self._starts[i] <= end:  # swallow right neighbors
            end = max(end, self._ends[i])
            del self._starts[i], self._ends[i]
        self._starts.insert(i, start)
        self._ends.insert(i, end)
