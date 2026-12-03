"""Work-time ledger: accumulated work seconds per worker session and workload level.

Driven by the identity events and by the per-track workload of every analyzed frame:

* Time is counted between consecutive analyzed frames of a track, at most ``max_credit_gap_s``
  at once (a stalled camera does not create work time).
* Only time with a measured workload level counts; total work time = light + moderate + heavy.
* An unidentified track keeps its time as *pending*. When the track is bound to a worker
  (``Bound``) the pending time is credited retroactively. It moves to the continuing track on
  ``Merged``, and is dropped on ``Released`` / ``Discarded`` (never identified).
* An identified track credits its worker's current session with the worker's representative
  level (closest camera, see :class:`LevelSource`), falling back to its own level.
* A worker seen by several cameras at once is counted once (:class:`IntervalSet`).
* A new session (``SessionStarted``) starts again from zero.

Ported from the legacy WorkforceHub (time accounting part).
"""

import threading
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol

from heatguard_core import (
    Bound,
    CameraId,
    Discarded,
    Expired,
    IdentityEvent,
    Merged,
    Released,
    SessionId,
    SessionStarted,
    TrackKey,
    WorkerAssignment,
    WorkerId,
    WorkloadLevel,
)
from heatguard_risk.layers.work_time.intervals import IntervalSet
from heatguard_risk.layers.workload import TrackWorkload

type Segment = tuple[float, float, WorkloadLevel]


class LevelSource(Protocol):
    """Where the ledger gets a worker's representative level (the workload layer)."""

    def representative_level(self, worker_id: WorkerId, now: float) -> WorkloadLevel | None: ...


@dataclass(frozen=True, slots=True)
class WorkTimeConfig:
    max_credit_gap_s: float = 1.0
    """Longest time credited between two analyzed frames of one track."""

    def __post_init__(self) -> None:
        if self.max_credit_gap_s <= 0:
            raise ValueError("max_credit_gap_s must be positive")


@dataclass(frozen=True, slots=True)
class SessionTime:
    worker_id: WorkerId
    session_id: SessionId
    started_t: float
    seconds: Mapping[WorkloadLevel, float]

    @property
    def total_seconds(self) -> float:
        return float(sum(self.seconds.values()))


@dataclass(slots=True)
class _Session:
    worker_id: WorkerId
    session_id: SessionId
    started_t: float
    seconds: dict[WorkloadLevel, float] = field(
        default_factory=lambda: dict.fromkeys(WorkloadLevel, 0.0)
    )
    covered: IntervalSet = field(default_factory=IntervalSet)

    def credit(self, start: float, end: float, level: WorkloadLevel) -> None:
        for a, b in self.covered.uncovered(start, end):
            self.seconds[level] += b - a
            self.covered.add(a, b)

    def snapshot(self) -> SessionTime:
        return SessionTime(self.worker_id, self.session_id, self.started_t, dict(self.seconds))


@dataclass(slots=True)
class _Track:
    last_t: float | None = None
    pending: list[Segment] = field(default_factory=list)
    session: SessionId | None = None


class WorkTimeLedger:
    """Thread-safe; ``ingest`` is called by every camera thread after identity and workload."""

    def __init__(self, config: WorkTimeConfig | None = None, levels: LevelSource | None = None):
        self.config = config or WorkTimeConfig()
        self._levels = levels
        self._lock = threading.Lock()
        self._sessions: dict[SessionId, _Session] = {}
        self._current: dict[WorkerId, SessionId] = {}  # insertion order = first seen
        self._tracks: dict[TrackKey, _Track] = {}

    # -- input ------------------------------------------------------------------

    def ingest(
        self,
        camera_id: CameraId,
        t: float,
        events: Sequence[IdentityEvent],
        assignments: Mapping[TrackKey, WorkerAssignment | None],
        samples: Sequence[TrackWorkload],
    ) -> None:
        """One analyzed frame of ``camera_id``: identity events first, then time since the
        previous frame of every observed track."""
        with self._lock:
            for event in events:
                self._apply(event)
            for sample in samples:
                if sample.track.camera_id != camera_id:
                    raise ValueError(f"sample of {sample.track} given for camera {camera_id}")
                self._credit_frame(t, sample, assignments.get(sample.track))

    def _apply(self, event: IdentityEvent) -> None:
        match event:
            case SessionStarted(worker_id, session_id, t0):
                self._session(worker_id, session_id, t0)
                self._current[worker_id] = session_id
            case Bound(track, worker_id, session_id, since_t):
                tr = self._tracks.setdefault(track, _Track())
                session = self._session(worker_id, session_id, since_t)
                for start, end, level in tr.pending:
                    if end > since_t:
                        session.credit(max(start, since_t), end, level)
                tr.pending = []
                tr.session = session_id
            case Released(track, _):
                tr = self._tracks.get(track)
                if tr is not None:
                    tr.pending, tr.session = [], None
            case Merged(source, target):
                src = self._tracks.pop(source, None)
                if src is None:
                    return
                tgt = self._tracks.setdefault(target, _Track())
                if tgt.session is not None:
                    session = self._sessions[tgt.session]
                    for start, end, level in src.pending:
                        session.credit(start, end, level)
                else:
                    tgt.pending = src.pending + tgt.pending
            case Expired(track, worker_id):
                if worker_id is not None:
                    self._tracks.pop(track, None)
                # an unidentified track waits for Merged or Discarded
            case Discarded(track):
                self._tracks.pop(track, None)

    def _session(self, worker_id: WorkerId, session_id: SessionId, started_t: float) -> _Session:
        session = self._sessions.get(session_id)
        if session is None:
            session = self._sessions[session_id] = _Session(worker_id, session_id, started_t)
            self._current.setdefault(worker_id, session_id)
        return session

    def _credit_frame(
        self, t: float, sample: TrackWorkload, assignment: WorkerAssignment | None
    ) -> None:
        tr = self._tracks.setdefault(sample.track, _Track())
        dt = 0.0 if tr.last_t is None else min(t - tr.last_t, self.config.max_credit_gap_s)
        tr.last_t = t
        if dt <= 0:
            return
        if assignment is None:
            if sample.level is not None:
                tr.pending.append((t - dt, t, sample.level))
            return
        tr.session = assignment.session_id
        level = None
        if self._levels is not None:
            level = self._levels.representative_level(assignment.worker_id, t)
        level = level or sample.level
        if level is not None:
            session = self._session(assignment.worker_id, assignment.session_id, t - dt)
            session.credit(t - dt, t, level)

    # -- output -----------------------------------------------------------------

    def current_session(self, worker_id: WorkerId) -> SessionTime | None:
        with self._lock:
            session_id = self._current.get(worker_id)
            return None if session_id is None else self._sessions[session_id].snapshot()

    def sessions(self) -> list[SessionTime]:
        """All sessions of this run, in the order they started."""
        with self._lock:
            return [s.snapshot() for s in self._sessions.values()]

    def workers(self) -> list[WorkerId]:
        with self._lock:
            return list(self._current)
