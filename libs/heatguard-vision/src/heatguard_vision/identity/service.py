"""``detect_workers``: person tracking + head tag reading + identity, for one camera frame.

This is the entry point for code that only needs "who is where" (e.g. the dashboard worker
integration). The full system pipeline runs the same steps itself because it also needs poses.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from heatguard_core import CameraId, Clock, SystemClock, TagRead, TrackKey, WorkerDetection
from heatguard_vision.apriltag import AprilTagDetector, pick_tag_for_person
from heatguard_vision.identity.resolver import IdentityResolver, IdentityUpdate, TrackObservation
from heatguard_vision.person import PersonTrack, PersonTracker


@dataclass(frozen=True, slots=True, eq=False)
class FrameIdentification:
    """Everything found in one frame, for callers that also want unidentified people."""

    camera_id: CameraId
    t: float
    persons: tuple[PersonTrack, ...]
    tags: dict[int, tuple[TagRead, ...]]
    """Tags read on each person's head, by track ID."""
    update: IdentityUpdate
    detections: tuple[WorkerDetection, ...]
    """Identified persons only."""


def identify_persons(
    image: np.ndarray,
    persons: list[PersonTrack],
    tag_detector: AprilTagDetector,
) -> tuple[list[TrackObservation], dict[int, tuple[TagRead, ...]]]:
    """Read head tags of tracked persons -> resolver input + raw tag reads per track."""
    observations: list[TrackObservation] = []
    tags_by_track: dict[int, tuple[TagRead, ...]] = {}
    for person in persons:
        tags = tag_detector.detect_on_head(image, person.box)
        chosen = pick_tag_for_person(tags, person.box)
        observations.append(
            TrackObservation(person.track_id, person.box, None if chosen is None else chosen.tag_id)
        )
        tags_by_track[person.track_id] = tuple(tags)
    return observations, tags_by_track


class WorkerIdService:
    """Identifies workers across cameras.

    Trackers and tag detectors keep per-camera state, so one of each is created per camera on
    first use through the given factories. The identity resolver is shared by all cameras.
    Calls for different cameras may run in parallel threads; calls for one camera must not.
    """

    def __init__(
        self,
        tracker_factory: Callable[[CameraId], PersonTracker],
        resolver: IdentityResolver | None = None,
        tag_detector_factory: Callable[[], AprilTagDetector] = AprilTagDetector,
        clock: Clock | None = None,
    ) -> None:
        self.resolver = resolver or IdentityResolver()
        self._tracker_factory = tracker_factory
        self._tag_detector_factory = tag_detector_factory
        self._clock = clock or SystemClock()
        self._lock = threading.Lock()
        self._per_camera: dict[CameraId, tuple[PersonTracker, AprilTagDetector]] = {}

    def _components(self, camera_id: CameraId) -> tuple[PersonTracker, AprilTagDetector]:
        with self._lock:
            if camera_id not in self._per_camera:
                self._per_camera[camera_id] = (
                    self._tracker_factory(camera_id),
                    self._tag_detector_factory(),
                )
            return self._per_camera[camera_id]

    def identify(
        self, image: np.ndarray, camera_id: CameraId, t: float | None = None
    ) -> FrameIdentification:
        t = self._clock.monotonic() if t is None else t
        tracker, tag_detector = self._components(camera_id)
        persons = tracker.track(image)
        observations, tags = identify_persons(image, persons, tag_detector)
        update = self.resolver.update(camera_id, t, observations)
        observed_at = self._clock.to_utc(t)
        detections = tuple(
            WorkerDetection(
                worker_id=a.worker_id,
                session_id=a.session_id,
                tag_id=a.tag_id,
                camera_id=camera_id,
                track_id=p.track_id,
                box=p.box.as_int_tuple(),
                confidence=a.confidence,
                observed_at=observed_at,
            )
            for p in persons
            if (a := update.assignments.get(TrackKey(camera_id, p.track_id))) is not None
        )
        return FrameIdentification(camera_id, t, tuple(persons), tags, update, detections)

    def detect_workers(
        self, image: np.ndarray, camera_id: CameraId, t: float | None = None
    ) -> list[WorkerDetection]:
        """Identified workers in one BGR frame of ``camera_id``.

        ``t`` is the frame time in the clock's monotonic seconds (default: now). Feed frames of
        one camera in time order; identity builds up over consecutive frames (tag votes).
        """
        return list(self.identify(image, camera_id, t).detections)
