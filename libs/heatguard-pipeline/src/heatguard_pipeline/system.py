"""SystemPipeline: N camera threads + shared identity / layers / fusion -> SceneState.

One process, one thread per camera (models per camera), one shared identity resolver so the
same worker is recognized across cameras. The caller (a viewer, a recorder, later the dashboard
worker) polls :meth:`snapshot` whenever :meth:`wait_for_update` reports new analysis.
"""

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from heatguard_core import (
    CameraId,
    CameraState,
    Clock,
    FakeClock,
    SceneState,
    SourceHealth,
    WorkerState,
    WorkloadLevel,
)
from heatguard_pipeline.camera_loop import CameraAnalyzer, CameraResult, CameraWorker, SharedState
from heatguard_risk.fusion import FusionPolicy, assess
from heatguard_risk.layers import Layer
from heatguard_risk.layers.skin_temp import SkinTempLayer
from heatguard_risk.layers.wbgt import WbgtLayer
from heatguard_vision.camera import CameraConfig, FrameSource


@dataclass(frozen=True, slots=True)
class CameraStatus:
    camera_id: CameraId
    name: str
    finished: bool
    error: str | None


class SystemPipeline:
    def __init__(
        self,
        cameras: Sequence[CameraConfig],
        shared: SharedState,
        skin_temp: SkinTempLayer,
        wbgt: WbgtLayer,
        fusion: FusionPolicy,
        clock: Clock,
        open_source: Callable[[CameraConfig], FrameSource],
        make_analyzer: Callable[[CameraId], CameraAnalyzer],
        rate_hz: float = 6.0,
        sensor_poll_s: float = 1.0,
    ) -> None:
        if not cameras:
            raise ValueError("at least one camera is needed")
        self.shared = shared
        self.skin_temp = skin_temp
        self.wbgt = wbgt
        self.fusion = fusion
        self.clock = clock
        self.rate_hz = rate_hz
        self._sensor_poll_s = sensor_poll_s
        self._last_poll: float | None = None
        self._video_time = isinstance(clock, FakeClock)
        """Deterministic file mode: "now" is the latest analyzed frame time."""
        self._cond = threading.Condition()
        self._latest: dict[CameraId, CameraResult] = {}
        self._updates = 0
        self._seen_updates = 0
        self._cameras = list(cameras)
        self._workers = [
            CameraWorker(c, open_source, make_analyzer, rate_hz, self._on_result) for c in cameras
        ]

    @property
    def layers(self) -> list[Layer]:
        return [self.shared.workload, self.shared.work_time, self.skin_temp, self.wbgt]

    # -- lifecycle ----------------------------------------------------------------

    def start(self) -> None:
        for worker in self._workers:
            worker.start()

    def stop(self, timeout_s: float = 5.0) -> None:
        for worker in self._workers:
            worker.stop()
        for worker in self._workers:
            worker.join(timeout_s)

    @property
    def running(self) -> bool:
        """False once every camera thread has ended (all files read, or errors)."""
        return any(not w.finished for w in self._workers)

    def status(self) -> list[CameraStatus]:
        return [
            CameraStatus(w.camera.camera_id, w.camera.display_name, w.finished, w.error)
            for w in self._workers
        ]

    # -- analysis results -------------------------------------------------------

    def _on_result(self, result: CameraResult) -> None:
        with self._cond:
            if self._video_time and isinstance(self.clock, FakeClock):
                if result.t > self.clock.monotonic():
                    self.clock.set(result.t)
            self._latest[result.camera_id] = result
            self._updates += 1
            self._cond.notify_all()

    def wait_for_update(self, timeout_s: float = 0.5) -> bool:
        """Block until a frame was analyzed since the last call (True) or timeout (False)."""
        with self._cond:
            if self._updates == self._seen_updates:
                self._cond.wait(timeout_s)
            changed = self._updates != self._seen_updates
            self._seen_updates = self._updates
            return changed

    def now(self) -> float:
        return self.clock.monotonic()

    # -- snapshot -----------------------------------------------------------------

    def _poll_sensors(self, now: float, visible: list[str]) -> None:
        if self._last_poll is not None and now - self._last_poll < self._sensor_poll_s:
            return
        self._last_poll = now
        self.wbgt.update(now)
        self.skin_temp.update(visible, now)

    def snapshot(self) -> tuple[SceneState, dict[CameraId, np.ndarray]]:
        """Current state of everything + the latest analyzed frame of every camera."""
        now = self.now()
        observed_at = self.clock.to_utc(now)
        s = self.shared
        with s.lock:
            presence = sorted(s.resolver.presence(now), key=lambda p: p.worker_id)
        self._poll_sensors(now, [p.worker_id for p in presence if p.visible])

        workers = []
        for p in presence:
            obs = s.workload.observation(p.worker_id, now) if p.visible else None
            session = s.work_time.session(p.worker_id)
            seconds = (
                dict(session.seconds) if session is not None else dict.fromkeys(WorkloadLevel, 0.0)
            )
            assessment = assess(p.worker_id, self.layers, self.fusion, now, observed_at)
            reading = self.skin_temp.reading(p.worker_id, now)
            workers.append(
                WorkerState(
                    worker_id=p.worker_id,
                    tag_id=p.tag_id,
                    session_id=p.session_id,
                    visible=p.visible,
                    camera_ids=p.camera_ids,
                    absent_s=p.absent_s,
                    level=None if obs is None else obs.level,
                    intensity=None if obs is None else obs.intensity,
                    work_seconds=seconds,
                    layer_scores=assessment.scores,
                    risk=assessment.risk,
                    skin_temp_deviation_c=None if reading is None else reading.deviation_c,
                )
            )

        with self._cond:
            latest = dict(self._latest)
        cameras = []
        frames: dict[CameraId, np.ndarray] = {}
        for worker in self._workers:
            cam = worker.camera
            result = latest.get(cam.camera_id)
            cameras.append(
                CameraState(
                    camera_id=cam.camera_id,
                    name=cam.display_name,
                    health=worker.health(),
                    analysis_hz=worker.pacer.effective_hz,
                    target_hz=self.rate_hz,
                    tracks=() if result is None else result.tracks,
                    falls=() if result is None else result.falls,
                )
            )
            if result is not None:
                frames[cam.camera_id] = result.image
        scene = SceneState(observed_at, tuple(cameras), tuple(workers), self.wbgt.site(now))
        return scene, frames

    def source_health(self) -> list[SourceHealth]:
        """Health of the sensor sources (cameras report through ``CameraState.health``)."""
        now = self.now()
        return [h for h in (self.skin_temp.health(now), self.wbgt.health(now)) if h is not None]
