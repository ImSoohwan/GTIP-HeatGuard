from datetime import UTC, datetime

from heatguard_core import (
    BBox,
    CameraState,
    LayerName,
    RiskIndex,
    SceneState,
    ScoreStatus,
    TrackKey,
    TrackState,
    WorkerState,
    WorkloadLevel,
)

T = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def test_scene_lookup_and_totals() -> None:
    track = TrackState(TrackKey("cam-0", 1), BBox(0, 0, 10, 20), worker_id="W-001")
    camera = CameraState("cam-0", "Camera 0", "live", 5.8, 6.0, tracks=(track,))
    worker = WorkerState(
        worker_id="W-001",
        tag_id=1,
        session_id="W-001/1",
        visible=True,
        camera_ids=("cam-0",),
        absent_s=0.0,
        level=WorkloadLevel.MODERATE,
        intensity=0.12,
        work_seconds={WorkloadLevel.LIGHT: 10.0, WorkloadLevel.MODERATE: 5.5},
        layer_scores={},
        risk=RiskIndex("W-001", None, ScoreStatus.UNAVAILABLE, "fusion@v1", T, (LayerName.WBGT,)),
    )
    scene = SceneState(T, cameras=(camera,), workers=(worker,))

    assert scene.camera("cam-0") is camera
    assert scene.camera("cam-9") is None
    assert scene.worker("W-001").total_work_seconds == 15.5
    assert scene.site.wbgt_status is ScoreStatus.UNAVAILABLE
