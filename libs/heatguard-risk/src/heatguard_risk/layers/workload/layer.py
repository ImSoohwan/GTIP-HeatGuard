"""Layer (1) work intensity: per-track intensity, per-worker representative level, score."""

import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from heatguard_core import (
    BBox,
    CameraId,
    Clock,
    Keypoints,
    LayerName,
    LayerScore,
    ScoreStatus,
    SystemClock,
    TrackKey,
    WorkerAssignment,
    WorkerId,
    WorkloadLevel,
    WorkloadObservation,
)
from heatguard_risk.layers.workload.classify import LevelThresholds, classify
from heatguard_risk.layers.workload.motion import MotionConfig, MotionState
from heatguard_risk.layers.workload.scoring import LevelTable
from heatguard_risk.scoring import ScoringPolicy


@dataclass(frozen=True, slots=True)
class WorkloadConfig:
    motion: MotionConfig = field(default_factory=MotionConfig)
    thresholds: LevelThresholds = field(default_factory=LevelThresholds)
    track_lost_s: float = 2.0
    """Forget a track's motion history after it has not been seen for this long."""
    reset_gap_s: float = 1.0
    """A track unseen for longer than this restarts its motion reference (no jump)."""
    pick_window_s: float = 0.5
    """Several cameras see the worker: pick among observations of the last ``pick_window_s``."""
    level_hold_s: float = 5.0
    """The score keeps the last level for this long after the worker was last measured."""

    def __post_init__(self) -> None:
        if min(self.track_lost_s, self.reset_gap_s, self.pick_window_s, self.level_hold_s) <= 0:
            raise ValueError("workload time settings must be positive")


@dataclass(frozen=True, slots=True, eq=False)
class PersonPose:
    """Input: one tracked person in one analyzed frame."""

    track_id: int
    box: BBox
    keypoints: Keypoints | None
    """None if pose estimation failed for this frame."""


@dataclass(frozen=True, slots=True, eq=False)
class TrackWorkload:
    """Output: work intensity of one tracked person in one analyzed frame."""

    track: TrackKey
    t: float
    box: BBox
    keypoints: Keypoints | None
    """Smoothed pose (for drawing); None if no pose was found in this frame."""
    intensity: float | None
    level: WorkloadLevel | None
    """None while the intensity is still being measured."""

    @property
    def body_height(self) -> float:
        return self.box.height


class TrackWorkloadEstimator:
    """Intensity of every tracked person of one camera. Not thread-safe: one per camera."""

    def __init__(self, camera_id: CameraId, config: WorkloadConfig | None = None) -> None:
        self.camera_id = camera_id
        self.config = config or WorkloadConfig()
        """May be replaced at any time (live tuning); used from the next update on."""
        self._states: dict[int, MotionState] = {}
        self._last_seen: dict[int, float] = {}

    def update(self, t: float, persons: Sequence[PersonPose]) -> list[TrackWorkload]:
        cfg = self.config
        out: list[TrackWorkload] = []
        for person in persons:
            state = self._states.get(person.track_id)
            if state is None:
                state = self._states[person.track_id] = MotionState()
            elif t - self._last_seen.get(person.track_id, t) > cfg.reset_gap_s:
                state.reset_reference()
            self._last_seen[person.track_id] = t
            if person.keypoints is not None:
                keypoints = state.update(t, person.keypoints, person.box, cfg.motion)
            else:
                keypoints = None
                state.no_pose(t)
            intensity = state.intensity(t, cfg.motion)
            out.append(
                TrackWorkload(
                    TrackKey(self.camera_id, person.track_id),
                    t,
                    person.box,
                    keypoints,
                    intensity,
                    classify(intensity, cfg.thresholds),
                )
            )
        for track_id in [k for k, v in self._last_seen.items() if t - v > cfg.track_lost_s]:
            del self._last_seen[track_id], self._states[track_id]
        return out


@dataclass(frozen=True, slots=True)
class _Seen:
    t: float
    camera_id: CameraId
    body_height: float
    level: WorkloadLevel | None
    intensity: float | None


@dataclass(slots=True)
class _WorkerRecord:
    recent: dict[CameraId, _Seen] = field(default_factory=dict)
    representative: _Seen | None = None
    """Last measured representative observation (level not None)."""


class WorkloadLayer:
    """Workload of every worker across all cameras.

    ``update`` may be called from several camera threads (one thread per camera).
    The representative observation of a worker seen by several cameras is the one with the
    largest body height (closest camera) among those with a measured level.
    """

    name = LayerName.WORKLOAD

    def __init__(
        self,
        config: WorkloadConfig | None = None,
        policy: ScoringPolicy[WorkloadLevel] | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.config = config or WorkloadConfig()
        self.policy: ScoringPolicy[WorkloadLevel] = policy or LevelTable()
        self._clock = clock or SystemClock()
        self._lock = threading.Lock()
        self._estimators: dict[CameraId, TrackWorkloadEstimator] = {}
        self._workers: dict[WorkerId, _WorkerRecord] = {}

    def update(
        self,
        camera_id: CameraId,
        t: float,
        persons: Sequence[PersonPose],
        assignments: Mapping[TrackKey, WorkerAssignment | None],
    ) -> list[TrackWorkload]:
        with self._lock:
            estimator = self._estimators.get(camera_id)
            if estimator is None:
                estimator = TrackWorkloadEstimator(camera_id, self.config)
                self._estimators[camera_id] = estimator
        results = estimator.update(t, persons)  # per-camera state: no lock needed
        with self._lock:
            touched: set[WorkerId] = set()
            for r in results:
                a = assignments.get(r.track)
                if a is None:
                    continue
                record = self._workers.setdefault(a.worker_id, _WorkerRecord())
                record.recent[camera_id] = _Seen(t, camera_id, r.body_height, r.level, r.intensity)
                touched.add(a.worker_id)
            for worker_id in touched:
                record = self._workers[worker_id]
                best = self._pick(record, t)
                if best is not None:
                    record.representative = best
        return results

    def _pick(self, record: _WorkerRecord, now: float) -> _Seen | None:
        candidates = [
            s
            for s in record.recent.values()
            if now - s.t <= self.config.pick_window_s and s.level is not None
        ]
        return max(candidates, key=lambda s: s.body_height) if candidates else None

    def representative_level(self, worker_id: WorkerId, now: float) -> WorkloadLevel | None:
        """Level of the closest camera that measured the worker within ``pick_window_s``."""
        with self._lock:
            record = self._workers.get(worker_id)
            best = None if record is None else self._pick(record, now)
            return None if best is None else best.level

    def _held(self, worker_id: WorkerId, now: float) -> _Seen | None:
        record = self._workers.get(worker_id)
        rep = None if record is None else record.representative
        if rep is None or now - rep.t > self.config.level_hold_s:
            return None
        return rep

    def observation(self, worker_id: WorkerId, now: float) -> WorkloadObservation | None:
        """Current workload of a worker for the dashboard (held for ``level_hold_s``)."""
        with self._lock:
            rep = self._held(worker_id, now)
        if rep is None or rep.level is None or rep.intensity is None:
            return None
        return WorkloadObservation(
            worker_id=worker_id,
            camera_id=rep.camera_id,
            level=rep.level,
            intensity=rep.intensity,
            window_seconds=self.config.motion.window_s,
            observed_at=self._clock.to_utc(rep.t),
        )

    def score(self, worker_id: WorkerId, now: float) -> LayerScore:
        observed_at = self._clock.to_utc(now)
        with self._lock:
            known = worker_id in self._workers
            rep = self._held(worker_id, now)
        if rep is None or rep.level is None:
            reason = "not measured recently" if known else "workload not measured yet"
            return LayerScore.unavailable(
                worker_id, self.name, self.policy.policy_id, observed_at, reason
            )
        return LayerScore(
            worker_id=worker_id,
            layer=self.name,
            score=self.policy.score(rep.level),
            status=ScoreStatus.OK,
            policy_id=self.policy.policy_id,
            observed_at=observed_at,
        )
