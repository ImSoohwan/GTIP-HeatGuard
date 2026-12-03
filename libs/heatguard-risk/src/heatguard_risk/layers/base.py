"""What every pre-detection layer offers to fusion and visualization."""

from typing import Protocol

from heatguard_core import LayerName, LayerScore, WorkerId


class Layer(Protocol):
    name: LayerName

    def score(self, worker_id: WorkerId, now: float) -> LayerScore:
        """Score of one worker at monotonic time ``now``; UNAVAILABLE instead of a guess."""
        ...
