"""Work-time ledger driven by synthetic identity events and workload samples."""

import pytest
from risk_helpers import sample

from heatguard_core import (
    Bound,
    Discarded,
    Expired,
    FakeClock,
    LayerName,
    Merged,
    Released,
    ScoreStatus,
    SessionStarted,
    TrackKey,
    WorkerAssignment,
    WorkerId,
    WorkloadLevel,
)
from heatguard_risk.layers.work_time import (
    IntervalSet,
    LinearRamp,
    WorkTimeConfig,
    WorkTimeLayer,
    WorkTimeLedger,
)

L, M, H = WorkloadLevel.LIGHT, WorkloadLevel.MODERATE, WorkloadLevel.HEAVY
W = "W-001"
T1 = TrackKey("cam-0", 1)
T2 = TrackKey("cam-0", 2)


def a(session: str = "W-001/1", worker: str = W) -> WorkerAssignment:
    return WorkerAssignment(worker, session, 1, 1.0)


def frame(ledger, t, track=T1, level=L, assignment=None, events=()):
    ledger.ingest(
        track.camera_id,
        t,
        events,
        {track: assignment},
        [sample(track.camera_id, track.track_id, t, level)],
    )


def total(ledger: WorkTimeLedger, worker: str = W) -> float:
    s = ledger.current_session(worker)
    return 0.0 if s is None else s.total_seconds


def bind_events(track=T1, since=0.0, session="W-001/1", new_session=True):
    events = [SessionStarted(W, session, since)] if new_session else []
    return events + [Bound(track, W, session, since)]


# --------------------------------------------------------------------------- intervals


def test_interval_set_merges_and_reports_gaps() -> None:
    s = IntervalSet()
    s.add(0, 1)
    s.add(2, 3)
    assert s.uncovered(0.5, 2.5) == [(1, 2)]
    s.add(1, 2)
    assert s.intervals == [(0, 3)] and s.total == 3
    s.add(5, 6)
    s.add(4, 5.5)
    assert s.intervals == [(0, 3), (4, 6)]
    assert s.uncovered(-1, 7) == [(-1, 0), (3, 4), (6, 7)]
    assert s.uncovered(3, 3) == []


# --------------------------------------------------------------------------- ledger


def test_pending_time_is_credited_when_the_track_is_bound() -> None:
    ledger = WorkTimeLedger()
    for t in (0.0, 0.5, 1.0):
        frame(ledger, t)  # unidentified: 1.0 s pending
    assert ledger.current_session(W) is None
    frame(ledger, 1.5, assignment=a(), events=bind_events(since=0.0))
    s = ledger.current_session(W)
    assert s is not None and s.total_seconds == pytest.approx(1.5)
    assert s.seconds[L] == pytest.approx(1.5)


def test_bound_since_limits_retroactive_credit() -> None:
    ledger = WorkTimeLedger()
    for t in (0.0, 0.5, 1.0):
        frame(ledger, t)
    frame(ledger, 1.5, assignment=a(), events=bind_events(since=0.75))
    assert total(ledger) == pytest.approx(0.25 + 0.5)


def test_never_identified_time_is_dropped() -> None:
    ledger = WorkTimeLedger()
    for t in (0.0, 0.5, 1.0):
        frame(ledger, t)
    ledger.ingest("cam-0", 3.5, [Expired(T1, None)], {}, [])
    ledger.ingest("cam-0", 7.0, [Discarded(T1)], {}, [])
    assert ledger.workers() == [] and ledger.sessions() == []


def test_merged_track_carries_pending_time() -> None:
    ledger = WorkTimeLedger()
    for t in (0.0, 0.5, 1.0):
        frame(ledger, t)  # track 1: 1.0 s pending
    ledger.ingest("cam-0", 3.5, [Expired(T1, None)], {}, [])
    frame(ledger, 4.0, track=T2, events=[Merged(T1, T2)])
    frame(ledger, 4.5, track=T2, assignment=a(), events=bind_events(T2, since=0.0))
    assert total(ledger) == pytest.approx(1.0 + 0.5)


def test_merge_into_bound_track_credits_directly() -> None:
    ledger = WorkTimeLedger()
    frame(ledger, 0.0, track=T2)
    frame(ledger, 0.5, track=T2, assignment=a(), events=bind_events(T2, since=0.0))
    frame(ledger, 0.0, track=T1)
    frame(ledger, 2.0, track=T1)  # 1.0 s pending (capped)
    ledger.ingest("cam-0", 4.5, [Merged(T1, T2)], {}, [])
    assert total(ledger) == pytest.approx(0.5 + 1.0)


def test_released_track_drops_pending_and_stops_crediting() -> None:
    ledger = WorkTimeLedger()
    frame(ledger, 0.0)
    frame(ledger, 0.5, assignment=a(), events=bind_events(since=0.0))
    frame(ledger, 1.0, events=[Released(T1, W)])  # no assignment any more -> pending
    frame(ledger, 1.5)
    assert total(ledger) == pytest.approx(0.5)


def test_two_cameras_count_the_same_time_once() -> None:
    ledger = WorkTimeLedger()
    c1 = TrackKey("cam-1", 7)
    frame(ledger, 0.0, assignment=a(), events=bind_events(since=0.0))
    frame(ledger, 0.0, track=c1, assignment=a(), events=[Bound(c1, W, "W-001/1", 0.0)])
    for t in (0.5, 1.0, 1.5, 2.0):
        frame(ledger, t, assignment=a())
        frame(ledger, t + 0.1, track=c1, assignment=a())  # slightly offset frames
    assert total(ledger) == pytest.approx(2.1)


def test_gap_between_frames_is_capped() -> None:
    ledger = WorkTimeLedger(WorkTimeConfig(max_credit_gap_s=1.0))
    frame(ledger, 0.0, assignment=a(), events=bind_events(since=0.0))
    frame(ledger, 5.0, assignment=a())
    assert total(ledger) == pytest.approx(1.0)


def test_unmeasured_level_is_not_work_time() -> None:
    ledger = WorkTimeLedger()
    frame(ledger, 0.0, level=None, assignment=a(), events=bind_events(since=0.0))
    frame(ledger, 0.5, level=None, assignment=a())
    frame(ledger, 1.0, level=M, assignment=a())
    s = ledger.current_session(W)
    assert s is not None and s.seconds == {L: 0.0, M: 0.5, H: 0.0}


class FixedLevels:
    def __init__(self, level: WorkloadLevel | None) -> None:
        self.level = level

    def representative_level(self, worker_id: WorkerId, now: float) -> WorkloadLevel | None:
        return self.level


def test_representative_level_wins_over_the_track_level() -> None:
    levels = FixedLevels(H)
    ledger = WorkTimeLedger(levels=levels)
    frame(ledger, 0.0, level=L, assignment=a(), events=bind_events(since=0.0))
    frame(ledger, 0.5, level=L, assignment=a())
    levels.level = None  # no representative -> the track's own level
    frame(ledger, 1.0, level=L, assignment=a())
    s = ledger.current_session(W)
    assert s is not None and (s.seconds[H], s.seconds[L]) == (0.5, 0.5)


def test_new_session_starts_from_zero() -> None:
    ledger = WorkTimeLedger()
    frame(ledger, 0.0, assignment=a(), events=bind_events(since=0.0))
    frame(ledger, 1.0, assignment=a())
    ledger.ingest("cam-0", 4.0, [Expired(T1, W)], {}, [])
    frame(ledger, 2000.0, track=T2)
    frame(
        ledger,
        2000.5,
        track=T2,
        assignment=a("W-001/2"),
        events=bind_events(T2, since=2000.0, session="W-001/2"),
    )
    s = ledger.current_session(W)
    assert s is not None and s.session_id == "W-001/2" and s.total_seconds == pytest.approx(0.5)
    assert [x.total_seconds for x in ledger.sessions()] == [1.0, 0.5]


def test_samples_from_another_camera_are_rejected() -> None:
    with pytest.raises(ValueError):
        WorkTimeLedger().ingest("cam-1", 0.0, [], {}, [sample("cam-0", 1, 0.0, L)])


# --------------------------------------------------------------------------- layer


def test_layer_scores_the_current_session() -> None:
    layer = WorkTimeLayer(policy=LinearRamp(0, 100), clock=FakeClock())
    s = layer.score(W, 0.0)
    assert s.status is ScoreStatus.UNAVAILABLE and s.layer is LayerName.WORK_TIME
    layer.ingest("cam-0", 0.0, bind_events(since=0.0), {T1: a()}, [sample("cam-0", 1, 0.0, L)])
    for i in range(1, 51):
        layer.ingest("cam-0", float(i), [], {T1: a()}, [sample("cam-0", 1, float(i), L)])
    s = layer.score(W, 50.0)
    assert (s.status, s.score) == (ScoreStatus.OK, pytest.approx(50.0))
    assert s.policy_id == "work_time.linear_ramp@provisional(zero_at_s=0,full_at_s=100)"
