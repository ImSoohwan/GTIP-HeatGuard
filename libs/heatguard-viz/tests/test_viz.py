"""Overlay options, compositor layout, labels and the video sink (synthetic scenes)."""

from datetime import UTC, datetime
from pathlib import Path

import cv2
import numpy as np
import pytest

from heatguard_core import (
    BBox,
    CameraState,
    LayerName,
    LayerScore,
    RiskIndex,
    SceneState,
    ScoreStatus,
    SiteState,
    TrackKey,
    TrackState,
    WorkerState,
    WorkloadLevel,
)
from heatguard_viz import HOTKEYS, OVERLAY_NAMES, Compositor, Layout, OverlayOptions, VideoSink
from heatguard_viz.mosaic import grid_shape
from heatguard_viz.overlays import label_lines, worker_rows
from heatguard_viz.text import put_text

AT = datetime(2026, 12, 3, 9, 0, tzinfo=UTC)


def worker(risk: float | None = 47.0, dummy: bool = True, visible: bool = True) -> WorkerState:
    status = ScoreStatus.DUMMY if dummy else ScoreStatus.OK
    if risk is None:
        r = RiskIndex("W-002", None, ScoreStatus.UNAVAILABLE, "f", AT, (LayerName.WBGT,))
    else:
        r = RiskIndex("W-002", risk, status, "f", AT)
    scores = {
        LayerName.WORKLOAD: LayerScore("W-002", LayerName.WORKLOAD, 60.0, ScoreStatus.OK, "p", AT),
        LayerName.WBGT: LayerScore.unavailable("W-002", LayerName.WBGT, "p", AT, "none"),
    }
    return WorkerState(
        worker_id="W-002",
        tag_id=2,
        session_id="W-002/1",
        visible=visible,
        camera_ids=("cam-0",) if visible else (),
        absent_s=0.0 if visible else 75.0,
        level=WorkloadLevel.MODERATE,
        intensity=0.12,
        work_seconds={WorkloadLevel.LIGHT: 30.0, WorkloadLevel.MODERATE: 60.0},
        layer_scores=scores,
        risk=r,
        skin_temp_deviation_c=0.4,
    )


def track(worker_id: str | None = "W-002") -> TrackState:
    return TrackState(
        TrackKey("cam-0", 1),
        BBox(300, 200, 420, 560),
        worker_id=worker_id,
        session_id=None if worker_id is None else "W-002/1",
        level=WorkloadLevel.MODERATE,
        intensity=0.12,
    )


def scene(n_cameras: int = 2) -> SceneState:
    cams = tuple(
        CameraState(f"cam-{i}", f"Camera {i}", "live", 5.0, 6.0, (track(),) if i == 0 else ())
        for i in range(n_cameras)
    )
    return SceneState(AT, cams, (worker(),), SiteState(29.4, ScoreStatus.DUMMY))


# --------------------------------------------------------------------------- options


def test_options_toggle_show_hide_language() -> None:
    o = OverlayOptions()
    assert not o.toggled("skeleton").skeleton
    o2 = o.with_overlays(show=["skin_temp", " fall"], hide=["panel", ""])
    assert o2.skin_temp and o2.fall and not o2.panel
    assert OverlayOptions().with_overlays(hide=["all"]).enabled() == []
    with pytest.raises(ValueError):
        o.with_overlays(show=["nope"])
    assert [o.lang, o.next_language().lang, o.next_language().next_language().lang] == [
        "en",
        "ko",
        "vi",
    ]
    assert set(HOTKEYS.values()) <= set(OVERLAY_NAMES) and "lang" not in OVERLAY_NAMES


def test_grid_shapes() -> None:
    assert [grid_shape(n) for n in (1, 2, 3, 4, 5, 9)] == [
        (1, 1),
        (2, 1),
        (2, 2),
        (2, 2),
        (3, 2),
        (3, 3),
    ]


# --------------------------------------------------------------------------- compositor


def frames(n: int) -> dict[str, np.ndarray]:
    return {f"cam-{i}": np.full((720, 1280, 3), 90, np.uint8) for i in range(n)}


def test_layout_with_and_without_panel() -> None:
    lay = Layout(cell=(640, 360), header_height=40, panel_width=400)
    comp = Compositor(OverlayOptions(), lay)
    out = comp.render(frames(2), scene(2))
    assert out.shape == (40 + 360, 2 * 640 + 400, 3)
    comp.options = comp.options.toggled("panel")
    assert comp.render(frames(2), scene(2)).shape == (400, 1280, 3)


def test_missing_frame_and_every_overlay_and_language_render() -> None:
    comp = Compositor(OverlayOptions().with_overlays(show=["all"]), Layout(cell=(480, 270)))
    for lang in ("en", "ko", "vi"):
        comp.options = OverlayOptions(lang=lang).with_overlays(show=["all"])
        out = comp.render({"cam-0": frames(1)["cam-0"]}, scene(3), show_help=True)
        assert out.shape[0] == 44 + 2 * 270


def test_overlays_change_the_image() -> None:
    base = Compositor(OverlayOptions().with_overlays(hide=["all"]), Layout(cell=(640, 360)))
    full = Compositor(OverlayOptions(), Layout(cell=(640, 360)))
    a = base.render(frames(1), scene(1))
    b = full.render(frames(1), scene(1))
    assert a.shape != b.shape or not np.array_equal(a, b)


def test_labels_never_invent_values() -> None:
    o = OverlayOptions(skin_temp=True)
    lines = [text for text, _, _ in label_lines(track(None), None, o)]
    assert lines == ["Unidentified | Moderate 0.12"]
    lines = [text for text, _, _ in label_lines(track(), worker(risk=None), o)]
    assert lines[0] == "W-002 | Moderate 0.12 | WL 60"
    assert lines[-1] == "Risk N/A"
    assert any("+0.4°C" in line for line in lines)
    dummy = [text for text, _, _ in label_lines(track(), worker(risk=47.0), o)]
    assert dummy[-1] == "Risk 47*"


def test_panel_rows_show_absence_and_scores() -> None:
    first, second = worker_rows(worker(visible=False), OverlayOptions())
    assert first == "W-002 #1  Away 00:01:15"
    assert second.startswith("-  00:01:30") and "WL 60" in second and "WB N/A" in second


def test_put_text_is_clipped_at_the_border() -> None:
    image = np.zeros((50, 80, 3), np.uint8)
    put_text(image, "very long label 한국어", 70, 45, "ko", 20)
    put_text(image, "x", -10, -10, "en", 12)
    assert image.any()


# --------------------------------------------------------------------------- recorder


def test_video_sink_matches_time_and_size(tmp_path: Path) -> None:
    path = tmp_path / "out.avi"
    sink = VideoSink(path, fps=6.0)
    big = np.zeros((120, 160, 3), np.uint8)
    sink.write(big, 0.0)
    sink.write(np.zeros((60, 80, 3), np.uint8), 1.0)  # different size -> resized
    assert sink.frames == 7  # 1 + 6 frames for one second at 6 fps
    assert sink.close() and not VideoSink(tmp_path / "none.avi", 6.0).close()
    cap = cv2.VideoCapture(str(path))
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    cap.release()
    assert count == 7 and w == 160
