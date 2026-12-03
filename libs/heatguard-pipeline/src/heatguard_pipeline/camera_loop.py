"""Per-camera analysis: one thread per camera, models per camera, shared state behind a lock.

Order of one tick (see docs/MIGRATION_PLAN.md §4-1):

1. person tracking, head tags, poses      - per camera, in parallel with other cameras
2. identity -> workload -> work-time ledger - shared state, under ``shared_lock``
3. fall model (optional)                    - per camera; drawn only, never confirmed here

Step 2 is cheap; holding one lock for it keeps identity events and work-time crediting of all
cameras in a consistent order.
"""

import threading
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from heatguard_core import CameraId, Detection, HealthState, Keypoints, TrackState
from heatguard_risk.layers.work_time import WorkTimeLayer
from heatguard_risk.layers.workload import PersonPose, WorkloadLayer
from heatguard_vision.apriltag import AprilTagDetector
from heatguard_vision.camera import CameraConfig, FrameSource, RatePacer
from heatguard_vision.fall import FallModel, fall_detections
from heatguard_vision.identity import IdentityResolver, identify_persons
from heatguard_vision.person import PersonTracker
from heatguard_vision.pose import PoseEstimator


@dataclass(frozen=True, slots=True, eq=False)
class CameraResult:
    """Output of one analyzed frame."""

    camera_id: CameraId
    t: float
    image: np.ndarray
    tracks: tuple[TrackState, ...]
    falls: tuple[Detection, ...] = ()


@dataclass(frozen=True, slots=True)
class FrameAnalysis:
    tracks: tuple[TrackState, ...]
    falls: tuple[Detection, ...] = ()


@dataclass(frozen=True, slots=True)
class SharedState:
    """Objects shared by all cameras; only touched while holding ``lock``."""

    resolver: IdentityResolver
    workload: WorkloadLayer
    work_time: WorkTimeLayer
    lock: threading.Lock


@dataclass(slots=True)
class Models:
    """Per-camera model instances (YOLO tracker state and MediaPipe are not shareable)."""

    tracker: PersonTracker
    tags: AprilTagDetector
    pose: PoseEstimator
    fall: FallModel | None = None
    """Optional; ``None`` = fall detection off."""
    fall_class_id: int = 0


class CameraAnalyzer:
    """Analysis of one camera's frames. Not thread-safe: one analyzer per camera thread."""

    def __init__(self, camera_id: CameraId, models: Models, shared: SharedState) -> None:
        self.camera_id = camera_id
        self._models = models
        self._shared = shared

    def analyze(self, image: np.ndarray, t: float) -> FrameAnalysis:
        m, cam = self._models, self.camera_id
        persons = m.tracker.track(image)
        observations, tags = identify_persons(image, persons, m.tags)
        keypoints: dict[int, Keypoints | None] = {
            p.track_id: m.pose.estimate(image, p.box) for p in persons
        }
        poses = [PersonPose(p.track_id, p.box, keypoints[p.track_id]) for p in persons]

        s = self._shared
        with s.lock:
            update = s.resolver.update(cam, t, observations)
            samples = s.workload.update(cam, t, poses, update.assignments)
            s.work_time.ingest(cam, t, update.events, update.assignments, samples)

        tracks = []
        for sample in samples:
            a = update.assignments.get(sample.track)
            tracks.append(
                TrackState(
                    key=sample.track,
                    box=sample.box,
                    keypoints=sample.keypoints,
                    tags=tags.get(sample.track.track_id, ()),
                    worker_id=None if a is None else a.worker_id,
                    session_id=None if a is None else a.session_id,
                    level=sample.level,
                    intensity=sample.intensity,
                )
            )
        falls: tuple[Detection, ...] = ()
        if m.fall is not None:
            falls = tuple(fall_detections(m.fall.detect(image), m.fall_class_id))
        return FrameAnalysis(tuple(tracks), falls)

    def close(self) -> None:
        close = getattr(self._models.pose, "close", None)
        if close is not None:
            close()


class CameraWorker(threading.Thread):
    """Reads one camera, paces the analysis and reports every analyzed frame."""

    def __init__(
        self,
        camera: CameraConfig,
        open_source: Callable[[CameraConfig], FrameSource],
        make_analyzer: Callable[[CameraId], CameraAnalyzer],
        rate_hz: float,
        on_result: Callable[[CameraResult], None],
    ) -> None:
        super().__init__(name=f"analysis-{camera.camera_id}", daemon=True)
        self.camera = camera
        self.pacer = RatePacer(rate_hz)
        self.error: str | None = None
        self._open_source = open_source
        self._make_analyzer = make_analyzer
        self._on_result = on_result
        self._stop_event = threading.Event()
        self._source: FrameSource | None = None
        self._finished = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    @property
    def finished(self) -> bool:
        """True once the thread ended (file fully read, error, or stopped)."""
        return self._finished.is_set()

    def health(self) -> HealthState:
        if self.error is not None:
            return "stopped"
        source = self._source
        return "connecting" if source is None else source.health()

    def run(self) -> None:
        analyzer: CameraAnalyzer | None = None
        try:
            analyzer = self._make_analyzer(self.camera.camera_id)
            self._source = self._open_source(self.camera)
            source = self._source
            while not self._stop_event.is_set():
                frame = source.next_frame(timeout_s=0.5)
                if frame is None:
                    if source.ended:
                        break
                    continue
                if not self.pacer.accept(frame.t):
                    continue
                out = analyzer.analyze(frame.image, frame.t)
                self._on_result(
                    CameraResult(self.camera.camera_id, frame.t, frame.image, out.tracks, out.falls)
                )
        except Exception as e:  # reported on screen and in the summary; other cameras go on
            self.error = f"{type(e).__name__}: {e}"
        finally:
            if self._source is not None:
                self._source.release()
            if analyzer is not None:
                analyzer.close()
            self._finished.set()
