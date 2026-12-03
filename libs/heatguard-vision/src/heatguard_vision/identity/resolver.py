"""Binds per-camera person tracks to workers through AprilTag reads.

Shared by all camera threads (thread-safe). Rules, kept from the legacy WorkforceHub:

* A track is bound to a worker once the same tag has been read ``bind_votes`` times. After that
  the track keeps the worker while it stays tracked, even when the tag is not visible.
* Votes for other tags decay on every read; a bound track switches worker only when another tag
  leads by ``switch_margin`` (tracker ID swaps).
* If one worker is bound to two tracks in the same camera, the track that read the tag most
  recently keeps it.
* An unidentified track that is lost and replaced by a new track nearby within ``relink_s``
  is continued by the new track (occlusions should not cut the unidentified history).
  Bound tracks are never relinked: the tag must be read again.

New in this version:

* ``worker_id`` is stable (see :mod:`registry`). A worker absent from all cameras for at least
  ``session_gap_min`` starts a new session (``W-002/2``) instead of becoming a new worker.

The resolver does not account for time. It reports what happened as :data:`IdentityEvent` s
so that the work-time ledger can credit time retroactively (pending time of a track is credited
when it is bound, moved on relink, and dropped if the track is never identified).
"""

import threading
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field

from heatguard_core import BBox, CameraId, SessionId, TrackKey, WorkerId
from heatguard_vision.identity.registry import IdentityConfig, WorkerRegistry

# --------------------------------------------------------------------------- inputs / outputs


@dataclass(frozen=True, slots=True)
class TrackObservation:
    """One tracked person in one analyzed frame."""

    track_id: int
    box: BBox
    tag_id: int | None = None
    """Tag read on this person's head in this frame, if any."""


@dataclass(frozen=True, slots=True)
class WorkerAssignment:
    worker_id: WorkerId
    session_id: SessionId
    tag_id: int
    confidence: float
    """Share of this track's (decayed) tag votes that agree with ``tag_id``."""


@dataclass(frozen=True, slots=True)
class SessionStarted:
    worker_id: WorkerId
    session_id: SessionId
    t: float


@dataclass(frozen=True, slots=True)
class Bound:
    """``track`` now belongs to the worker. Pending time since ``since_t`` belongs to it too."""

    track: TrackKey
    worker_id: WorkerId
    session_id: SessionId
    since_t: float


@dataclass(frozen=True, slots=True)
class Released:
    """``track`` no longer belongs to ``worker_id`` (duplicate in the same camera, or switch)."""

    track: TrackKey
    worker_id: WorkerId


@dataclass(frozen=True, slots=True)
class Merged:
    """Unidentified track ``source`` was continued by ``target``; its history moves over."""

    source: TrackKey
    target: TrackKey


@dataclass(frozen=True, slots=True)
class Expired:
    """``track`` left the camera. ``worker_id`` is None if it was never identified."""

    track: TrackKey
    worker_id: WorkerId | None


@dataclass(frozen=True, slots=True)
class Discarded:
    """Unidentified ``track`` will never be continued; its pending history can be dropped."""

    track: TrackKey


type IdentityEvent = SessionStarted | Bound | Released | Merged | Expired | Discarded


@dataclass(frozen=True, slots=True)
class IdentityUpdate:
    camera_id: CameraId
    t: float
    assignments: dict[TrackKey, WorkerAssignment | None]
    """Every observed track of this frame; None while unidentified."""
    events: tuple[IdentityEvent, ...]
    """In the order they happened."""


@dataclass(frozen=True, slots=True)
class WorkerPresence:
    worker_id: WorkerId
    tag_id: int
    session_id: SessionId
    visible: bool
    camera_ids: tuple[CameraId, ...]
    absent_s: float
    last_seen_t: float | None


# --------------------------------------------------------------------------- internal state


@dataclass(slots=True)
class _Worker:
    worker_id: WorkerId
    tag_id: int
    session_no: int = 1
    last_seen: float | None = None
    cameras: dict[CameraId, float] = field(default_factory=dict)

    @property
    def session_id(self) -> SessionId:
        return f"{self.worker_id}/{self.session_no}"


@dataclass(slots=True)
class _Track:
    first_seen: float
    last_t: float | None = None
    votes: Counter[int] = field(default_factory=Counter)
    last_tag_t: float = float("-inf")
    worker: _Worker | None = None
    bound_tag: int | None = None
    last_box: BBox | None = None

    def vote(self, tag_id: int, t: float, cfg: IdentityConfig) -> str | None:
        """Register a tag read -> ``"bind"``, ``"switch"`` or None."""
        for other in list(self.votes):
            if other != tag_id:
                self.votes[other] *= cfg.vote_decay
        self.votes[tag_id] += 1
        self.last_tag_t = t
        best, count = self.votes.most_common(1)[0]
        if self.worker is None:
            return "bind" if count >= cfg.bind_votes else None
        if best != self.bound_tag and count >= self.votes[self.bound_tag] + cfg.switch_margin:
            return "switch"
        return None

    def confidence(self) -> float:
        total = sum(self.votes.values())
        if self.bound_tag is None or total <= 0:
            return 0.0
        return float(self.votes[self.bound_tag] / total)


# --------------------------------------------------------------------------- resolver


class IdentityResolver:
    def __init__(self, config: IdentityConfig | None = None) -> None:
        self.config = config or IdentityConfig()
        self._registry = WorkerRegistry(self.config)
        self._lock = threading.Lock()
        self._workers: dict[WorkerId, _Worker] = {}  # insertion order = registration order
        self._tracks: dict[TrackKey, _Track] = {}
        self._lost: defaultdict[CameraId, list[tuple[TrackKey, _Track]]] = defaultdict(list)

    # -- public ---------------------------------------------------------------

    def update(
        self, camera_id: CameraId, t: float, observations: Sequence[TrackObservation]
    ) -> IdentityUpdate:
        """Process one analyzed frame of ``camera_id`` at time ``t`` (monotonic seconds)."""
        with self._lock:
            events: list[IdentityEvent] = []
            self._prune_lost(camera_id, t, events)

            seen: list[tuple[TrackKey, _Track]] = []
            for ob in observations:
                key = TrackKey(camera_id, ob.track_id)
                track = self._tracks.get(key)
                if track is None:
                    track = self._tracks[key] = _Track(first_seen=t)
                    self._relink_new(key, track, ob.box, t, events)
                track.last_box = ob.box
                if ob.tag_id is not None:
                    self._read_tag(key, track, ob.tag_id, t, events)
                seen.append((key, track))

            self._release_duplicates(seen, events)

            assignments: dict[TrackKey, WorkerAssignment | None] = {}
            for key, track in seen:
                track.last_t = t
                worker = track.worker
                if worker is None or track.bound_tag is None:
                    assignments[key] = None
                    continue
                worker.last_seen = t
                worker.cameras[camera_id] = t
                assignments[key] = WorkerAssignment(
                    worker.worker_id, worker.session_id, track.bound_tag, track.confidence()
                )

            self._expire(camera_id, t, events)
            return IdentityUpdate(camera_id, t, assignments, tuple(events))

    def presence(self, now: float) -> list[WorkerPresence]:
        """All workers seen in this run, in registration order."""
        hold = self.config.visible_hold_s
        with self._lock:
            rows = []
            for w in self._workers.values():
                visible = w.last_seen is not None and now - w.last_seen <= hold
                cams = tuple(sorted(c for c, ct in w.cameras.items() if now - ct <= hold))
                absent = 0.0 if visible or w.last_seen is None else max(0.0, now - w.last_seen)
                rows.append(
                    WorkerPresence(
                        w.worker_id, w.tag_id, w.session_id, visible, cams, absent, w.last_seen
                    )
                )
            return rows

    # -- tag voting / registration ---------------------------------------------

    def _read_tag(
        self, key: TrackKey, track: _Track, tag_id: int, t: float, events: list[IdentityEvent]
    ) -> None:
        if self._registry.worker_id_for(tag_id) is None:
            return  # tag not allowed by the registry: ignore the read entirely
        action = track.vote(tag_id, t, self.config)
        if action is None:
            return
        best = track.votes.most_common(1)[0][0]
        if action == "switch" and track.worker is not None:
            events.append(Released(key, track.worker.worker_id))
            start_t = t  # time before the switch stays with the previous worker
        else:
            start_t = track.first_seen
        worker = self._resolve(best, start_t, t, events)
        track.worker, track.bound_tag = worker, best
        events.append(Bound(key, worker.worker_id, worker.session_id, start_t))

    def _resolve(
        self, tag_id: int, start_t: float, now: float, events: list[IdentityEvent]
    ) -> _Worker:
        """Worker for a tag; opens a new session if the worker was away for too long.

        ``start_t`` is when this person (re)appeared, i.e. the first sighting of the track.
        """
        worker_id = self._registry.worker_id_for(tag_id)
        assert worker_id is not None
        worker = self._workers.get(worker_id)
        if worker is None:
            worker = self._workers[worker_id] = _Worker(worker_id, tag_id)
            events.append(SessionStarted(worker_id, worker.session_id, start_t))
            return worker
        worker.tag_id = tag_id
        if worker.last_seen is not None:
            visible = now - worker.last_seen <= self.config.visible_hold_s
            gap = 0.0 if visible else start_t - worker.last_seen
            if gap >= self.config.session_gap_s:
                worker.session_no += 1
                worker.cameras.clear()
                events.append(SessionStarted(worker_id, worker.session_id, start_t))
        return worker

    def _release_duplicates(
        self, seen: list[tuple[TrackKey, _Track]], events: list[IdentityEvent]
    ) -> None:
        """One worker bound to two tracks in one camera: keep the latest tag reader."""
        keeper: dict[WorkerId, tuple[TrackKey, _Track]] = {}
        for key, track in seen:
            if track.worker is None:
                continue
            wid = track.worker.worker_id
            other = keeper.get(wid)
            if other is None:
                keeper[wid] = (key, track)
                continue
            if track.last_tag_t >= other[1].last_tag_t:
                keeper[wid] = (key, track)
                loser_key, loser = other
            else:
                loser_key, loser = key, track
            if loser.bound_tag is not None:
                loser.votes.pop(loser.bound_tag, None)
            loser.worker, loser.bound_tag = None, None
            events.append(Released(loser_key, wid))

    # -- relinking unidentified tracks -----------------------------------------

    def _near(self, box_a: BBox | None, box_b: BBox | None) -> float | None:
        """Center distance if within ``relink_distance`` box heights, else None."""
        if box_a is None or box_b is None:
            return None
        (ax, ay), (bx, by) = box_a.center, box_b.center
        distance = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
        height = max(box_a.height, box_b.height, 1.0)
        return distance if distance <= height * self.config.relink_distance else None

    @staticmethod
    def _inherit(target: _Track, source: _Track) -> None:
        if target.worker is None:
            target.first_seen = min(target.first_seen, source.first_seen)
            target.votes.update(source.votes)

    def _relink_new(
        self, key: TrackKey, track: _Track, box: BBox, t: float, events: list[IdentityEvent]
    ) -> None:
        """A new track continues the closest recently lost unidentified track, if any."""
        lost = self._lost[key.camera_id]
        best: tuple[TrackKey, _Track] | None = None
        best_d: float | None = None
        for candidate in lost:
            d = self._near(candidate[1].last_box, box)
            if d is not None and (best_d is None or d < best_d):
                best, best_d = candidate, d
        if best is not None:
            lost.remove(best)
            self._inherit(track, best[1])
            events.append(Merged(best[0], key))

    def _expire(self, camera_id: CameraId, t: float, events: list[IdentityEvent]) -> None:
        """Drop tracks not seen for ``track_lost_s``. An unidentified one is handed to a track
        that started nearby around when it vanished, or kept for ``relink_s`` as a candidate."""
        cfg = self.config
        gone = [
            k
            for k, tr in self._tracks.items()
            if k.camera_id == camera_id
            and tr.last_t is not None
            and t - tr.last_t > cfg.track_lost_s
        ]
        for key in gone:
            old = self._tracks.pop(key)
            if old.worker is not None:
                events.append(Expired(key, old.worker.worker_id))
                continue
            assert old.last_t is not None
            best: tuple[TrackKey, _Track] | None = None
            best_d: float | None = None
            for k2, candidate in self._tracks.items():
                if k2.camera_id != camera_id:
                    continue
                if not old.last_t - 0.5 <= candidate.first_seen <= old.last_t + cfg.relink_s:
                    continue
                d = self._near(old.last_box, candidate.last_box)
                if d is not None and (best_d is None or d < best_d):
                    best, best_d = (k2, candidate), d
            if best is not None:
                self._inherit(best[1], old)
                events.append(Merged(key, best[0]))
            else:
                self._lost[camera_id].append((key, old))

    def _prune_lost(self, camera_id: CameraId, t: float, events: list[IdentityEvent]) -> None:
        keep = []
        for key, track in self._lost[camera_id]:
            assert track.last_t is not None
            if t - track.last_t <= self.config.relink_s:
                keep.append((key, track))
            else:
                events.append(Discarded(key))
        self._lost[camera_id] = keep
