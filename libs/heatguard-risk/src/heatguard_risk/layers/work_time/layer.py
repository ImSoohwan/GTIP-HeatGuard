"""Layer (2) total work time: score of the work seconds of the worker's current session."""

from collections.abc import Mapping, Sequence

from heatguard_core import (
    CameraId,
    Clock,
    IdentityEvent,
    LayerName,
    LayerScore,
    ScoreStatus,
    SystemClock,
    TrackKey,
    WorkerAssignment,
    WorkerId,
)
from heatguard_risk.layers.work_time.ledger import (
    LevelSource,
    SessionTime,
    WorkTimeConfig,
    WorkTimeLedger,
)
from heatguard_risk.layers.work_time.scoring import LinearRamp
from heatguard_risk.layers.workload import TrackWorkload
from heatguard_risk.scoring import ScoringPolicy


class WorkTimeLayer:
    """Takes its time slices and levels from the workload layer (``levels``)."""

    name = LayerName.WORK_TIME

    def __init__(
        self,
        config: WorkTimeConfig | None = None,
        policy: ScoringPolicy[float] | None = None,
        levels: LevelSource | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.ledger = WorkTimeLedger(config, levels)
        self.policy: ScoringPolicy[float] = policy or LinearRamp()
        self._clock = clock or SystemClock()

    def ingest(
        self,
        camera_id: CameraId,
        t: float,
        events: Sequence[IdentityEvent],
        assignments: Mapping[TrackKey, WorkerAssignment | None],
        samples: Sequence[TrackWorkload],
    ) -> None:
        self.ledger.ingest(camera_id, t, events, assignments, samples)

    def session(self, worker_id: WorkerId) -> SessionTime | None:
        return self.ledger.current_session(worker_id)

    def score(self, worker_id: WorkerId, now: float) -> LayerScore:
        observed_at = self._clock.to_utc(now)
        session = self.ledger.current_session(worker_id)
        if session is None:
            return LayerScore.unavailable(
                worker_id, self.name, self.policy.policy_id, observed_at, "unknown worker"
            )
        return LayerScore(
            worker_id=worker_id,
            layer=self.name,
            score=self.policy.score(session.total_seconds),
            status=ScoreStatus.OK,
            policy_id=self.policy.policy_id,
            observed_at=observed_at,
        )
