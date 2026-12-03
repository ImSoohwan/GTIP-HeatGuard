"""Identity scenarios with synthetic tracks (no models, no images)."""

import pytest

from heatguard_core import BBox, TrackKey
from heatguard_vision.identity import (
    Bound,
    Discarded,
    Expired,
    IdentityConfig,
    IdentityResolver,
    Merged,
    Released,
    SessionStarted,
    TrackObservation,
    WorkerMapping,
    default_worker_id,
)

CAM = "cam-0"
BOX = BBox(100, 100, 200, 400)


def ob(track_id: int, tag: int | None = None, box: BBox = BOX) -> TrackObservation:
    return TrackObservation(track_id, box, tag)


def shifted(box: BBox, dx: float) -> BBox:
    return BBox(box.x1 + dx, box.y1, box.x2 + dx, box.y2)


def test_default_worker_id() -> None:
    assert default_worker_id(2) == "W-002"
    assert default_worker_id(1234) == "W-1234"


def test_track_binds_after_two_reads_and_keeps_worker_without_tag() -> None:
    r = IdentityResolver()
    u = r.update(CAM, 0.0, [ob(1, tag=2)])
    assert u.assignments[TrackKey(CAM, 1)] is None
    u = r.update(CAM, 0.2, [ob(1, tag=2)])
    a = u.assignments[TrackKey(CAM, 1)]
    assert a is not None and (a.worker_id, a.session_id, a.tag_id) == ("W-002", "W-002/1", 2)
    assert u.events == (
        SessionStarted("W-002", "W-002/1", 0.0),
        Bound(TrackKey(CAM, 1), "W-002", "W-002/1", since_t=0.0),
    )
    u = r.update(CAM, 0.4, [ob(1)])
    assert u.assignments[TrackKey(CAM, 1)].worker_id == "W-002"


def test_confidence_reflects_vote_share() -> None:
    r = IdentityResolver()
    r.update(CAM, 0.0, [ob(1, tag=5)])
    r.update(CAM, 0.1, [ob(1, tag=2)])
    r.update(CAM, 0.2, [ob(1, tag=2)])  # bound to 2; tag 5 vote decayed twice
    a = r.update(CAM, 0.3, [ob(1)]).assignments[TrackKey(CAM, 1)]
    assert a.tag_id == 2
    assert a.confidence == pytest.approx(2 / (2 + 0.64))


def test_switch_needs_margin() -> None:
    r = IdentityResolver()
    for i in range(2):
        r.update(CAM, i * 0.1, [ob(1, tag=1)])
    t = 0.2
    # votes {1: 2}; reads of tag 2 decay tag 1 by 0.8 each time:
    # 1 vs 1.6, 2 vs 1.28, 3 vs 1.02 -> lead < 3; 4 vs 0.82 -> lead >= 3, switch
    for _ in range(3):
        u = r.update(CAM, t, [ob(1, tag=2)])
        assert u.assignments[TrackKey(CAM, 1)].worker_id == "W-001"
        t += 0.1
    u = r.update(CAM, t, [ob(1, tag=2)])
    assert u.assignments[TrackKey(CAM, 1)].worker_id == "W-002"
    assert Released(TrackKey(CAM, 1), "W-001") in u.events
    assert Bound(TrackKey(CAM, 1), "W-002", "W-002/1", since_t=t) in u.events


def test_registry_mapping_and_ignored_tags() -> None:
    cfg = IdentityConfig(unknown_tags="ignore", workers=(WorkerMapping(7, "W-002"),))
    r = IdentityResolver(cfg)
    for i in range(3):
        u = r.update(CAM, i * 0.1, [ob(1, tag=7), ob(2, tag=9, box=shifted(BOX, 500))])
    assert u.assignments[TrackKey(CAM, 1)].worker_id == "W-002"
    assert u.assignments[TrackKey(CAM, 2)] is None


def test_duplicate_tracks_in_one_camera_keep_latest_tag_reader() -> None:
    r = IdentityResolver()
    other = shifted(BOX, 400)
    r.update(CAM, 0.0, [ob(1, tag=3), ob(2, box=other)])
    r.update(CAM, 0.1, [ob(1, tag=3), ob(2, box=other)])
    r.update(CAM, 0.2, [ob(1), ob(2, tag=3, box=other)])
    u = r.update(CAM, 0.3, [ob(1), ob(2, tag=3, box=other)])
    assert u.assignments[TrackKey(CAM, 2)].worker_id == "W-003"
    assert u.assignments[TrackKey(CAM, 1)] is None
    assert Released(TrackKey(CAM, 1), "W-003") in u.events


def test_lost_unidentified_track_is_continued_by_new_nearby_track() -> None:
    r = IdentityResolver()
    r.update(CAM, 0.0, [ob(1, tag=4)])  # one vote only, still unidentified
    # track 1 disappears; expires after track_lost_s (2 s) -> kept as relink candidate
    u = r.update(CAM, 2.5, [])
    assert u.events == ()
    u = r.update(CAM, 3.0, [ob(2, box=shifted(BOX, 30))])
    assert Merged(TrackKey(CAM, 1), TrackKey(CAM, 2)) in u.events
    # inherited vote + one new read = bound, and the person "appeared" at t=0
    u = r.update(CAM, 3.2, [ob(2, tag=4, box=shifted(BOX, 30))])
    assert Bound(TrackKey(CAM, 2), "W-004", "W-004/1", since_t=0.0) in u.events


def test_far_new_track_does_not_relink_and_candidate_is_discarded() -> None:
    r = IdentityResolver()
    r.update(CAM, 0.0, [ob(1)])
    r.update(CAM, 2.5, [])
    u = r.update(CAM, 2.6, [ob(2, box=shifted(BOX, 1000))])
    assert not any(isinstance(e, Merged) for e in u.events)
    u = r.update(CAM, 3.1, [ob(2, box=shifted(BOX, 1000))])  # 3.1 s after last sighting
    assert Discarded(TrackKey(CAM, 1)) in u.events


def test_track_that_started_while_old_one_faded_inherits_on_expiry() -> None:
    r = IdentityResolver()
    r.update(CAM, 0.0, [ob(1)])
    r.update(CAM, 0.5, [ob(2, box=shifted(BOX, 20))])  # new ID while 1 is not yet expired
    u = r.update(CAM, 2.1, [ob(2, box=shifted(BOX, 20))])
    assert Merged(TrackKey(CAM, 1), TrackKey(CAM, 2)) in u.events


def test_bound_tracks_are_not_relinked() -> None:
    r = IdentityResolver()
    r.update(CAM, 0.0, [ob(1, tag=1)])
    r.update(CAM, 0.1, [ob(1, tag=1)])
    u = r.update(CAM, 2.5, [])
    assert Expired(TrackKey(CAM, 1), "W-001") in u.events
    u = r.update(CAM, 2.6, [ob(2)])
    assert u.assignments[TrackKey(CAM, 2)] is None
    assert not any(isinstance(e, Merged) for e in u.events)


def bind(r: IdentityResolver, cam: str, track_id: int, tag: int, t: float) -> None:
    r.update(cam, t, [ob(track_id, tag=tag)])
    r.update(cam, t + 0.1, [ob(track_id, tag=tag)])


def test_short_absence_keeps_session_long_absence_starts_new_one() -> None:
    cfg = IdentityConfig(session_gap_min=1.0)  # 60 s
    r = IdentityResolver(cfg)
    bind(r, CAM, 1, tag=6, t=0.0)
    r.update(CAM, 10.0, [ob(1)])
    r.update(CAM, 13.0, [])  # track 1 expires
    bind(r, CAM, 2, tag=6, t=50.0)  # back after 40 s
    assert r.presence(50.1)[0].session_id == "W-006/1"
    r.update(CAM, 53.0, [])
    r.update(CAM, 200.0, [ob(3, tag=6)])  # back after ~150 s
    u = r.update(CAM, 200.1, [ob(3, tag=6)])
    assert SessionStarted("W-006", "W-006/2", 200.0) in u.events
    assert u.assignments[TrackKey(CAM, 3)].session_id == "W-006/2"


def test_same_worker_on_two_cameras_is_one_worker_in_one_session() -> None:
    r = IdentityResolver(IdentityConfig(session_gap_min=0.01))  # 0.6 s
    bind(r, "cam-0", 1, tag=8, t=0.0)
    r.update("cam-0", 5.0, [ob(1)])
    bind(r, "cam-1", 1, tag=8, t=5.0)  # visible in cam-0 right now -> no new session
    presence = r.presence(5.2)
    assert len(presence) == 1
    p = presence[0]
    assert p.session_id == "W-008/1"
    assert p.camera_ids == ("cam-0", "cam-1")
    assert p.visible and p.absent_s == 0.0


def test_presence_reports_absence() -> None:
    r = IdentityResolver()
    bind(r, CAM, 1, tag=1, t=0.0)
    p = r.presence(10.1)[0]
    assert not p.visible and p.camera_ids == () and p.absent_s == pytest.approx(10.0)


def test_config_validation() -> None:
    with pytest.raises(ValueError):
        IdentityConfig(workers=(WorkerMapping(1, "A"), WorkerMapping(1, "B")))
    with pytest.raises(ValueError):
        IdentityConfig(bind_votes=0)
