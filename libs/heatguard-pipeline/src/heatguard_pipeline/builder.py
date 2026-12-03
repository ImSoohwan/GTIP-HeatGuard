"""SystemConfig -> a ready-to-start SystemPipeline (which layers, sources, policies, models)."""

import threading
from dataclasses import replace
from datetime import UTC, datetime

from heatguard_core import CameraId, Clock, FakeClock, LayerName, RuntimePaths, SystemClock
from heatguard_pipeline.camera_loop import CameraAnalyzer, Models, SharedState
from heatguard_pipeline.config import SystemConfig
from heatguard_pipeline.system import SystemPipeline
from heatguard_risk.fusion import build_fusion
from heatguard_risk.layers.skin_temp import SkinTempLayer
from heatguard_risk.layers.wbgt import WbgtLayer
from heatguard_risk.layers.work_time import WorkTimeLayer
from heatguard_risk.layers.workload import WorkloadLayer
from heatguard_risk.policies import build_policy
from heatguard_vision.apriltag import AprilTagDetector
from heatguard_vision.camera import CameraConfig, FrameSource, is_file_source, open_source
from heatguard_vision.fall import YoloFallModel
from heatguard_vision.identity import IdentityResolver
from heatguard_vision.models import resolve_model
from heatguard_vision.person import YoloPersonTracker
from heatguard_vision.pose import MediaPipePoseEstimator


def check_models(config: SystemConfig, paths: RuntimePaths) -> list[str]:
    """Missing model files, as messages (empty list = all present)."""
    missing = []
    for what, name in (("person", config.person.model), ("pose", config.pose.model)):
        path = resolve_model(name, paths.models_dir)
        if not path.is_file():
            missing.append(f"{what} model not found: {path} (run scripts/fetch_models.py)")
    if config.analysis.fall_detection:
        path = resolve_model(config.fall.model, paths.models_dir)
        if not path.is_file():
            missing.append(
                f"fall model not found: {path} (not public: copy the weights into the models dir)"
            )
    return missing


def build_system(
    config: SystemConfig, paths: RuntimePaths, clock: Clock | None = None
) -> SystemPipeline:
    """Builds everything; models are loaded later, inside each camera thread."""
    if not config.cameras:
        raise ValueError("no cameras configured")
    every_frame = config.analysis.every_frame
    if every_frame and not all(is_file_source(c.source) for c in config.cameras):
        raise ValueError("analysis.every_frame needs video files as camera sources")
    cameras = [replace(c, realtime=not every_frame) for c in config.cameras]
    if clock is None:
        clock = FakeClock(start_utc=datetime.now(UTC)) if every_frame else SystemClock()

    workload = WorkloadLayer(
        config.workload, build_policy(LayerName.WORKLOAD, config.scoring.workload), clock
    )
    shared = SharedState(
        resolver=IdentityResolver(config.identity),
        workload=workload,
        work_time=WorkTimeLayer(
            config.work_time,
            build_policy(LayerName.WORK_TIME, config.scoring.work_time),
            levels=workload,
            clock=clock,
        ),
        lock=threading.Lock(),
    )
    skin_temp = SkinTempLayer(
        config.skin_temp,
        policy=build_policy(LayerName.SKIN_TEMP, config.scoring.skin_temp),
        clock=clock,
    )
    wbgt = WbgtLayer(
        config.wbgt, policy=build_policy(LayerName.WBGT, config.scoring.wbgt), clock=clock
    )

    person_model = resolve_model(config.person.model, paths.models_dir)
    pose_model = resolve_model(config.pose.model, paths.models_dir)
    fall_model = resolve_model(config.fall.model, paths.models_dir)
    use_fall = config.analysis.fall_detection

    def make_analyzer(camera_id: CameraId) -> CameraAnalyzer:
        models = Models(
            tracker=YoloPersonTracker(person_model, config.person),
            tags=AprilTagDetector(config.apriltag),
            pose=MediaPipePoseEstimator(pose_model, config.pose),
            fall=YoloFallModel(fall_model, config.fall) if use_fall else None,
            fall_class_id=config.fall.fall_class_id,
        )
        return CameraAnalyzer(camera_id, models, shared)

    def open_camera(camera: CameraConfig) -> FrameSource:
        return open_source(camera, clock)

    return SystemPipeline(
        cameras=cameras,
        shared=shared,
        skin_temp=skin_temp,
        wbgt=wbgt,
        fusion=build_fusion(config.fusion),
        clock=clock,
        open_source=open_camera,
        make_analyzer=make_analyzer,
        rate_hz=config.analysis.rate_hz,
        sensor_poll_s=config.analysis.sensor_poll_s,
    )
