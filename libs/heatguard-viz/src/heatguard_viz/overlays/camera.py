"""Overlays drawn on one camera frame (in frame pixels, before the mosaic is built).

Each function draws one kind of information; :func:`draw_camera` calls the enabled ones in a
fixed z-order: boxes, skeleton, tags, falls, labels, HUD.
"""

from collections.abc import Mapping

import cv2
import numpy as np

from heatguard_core import SKELETON, CameraState, TrackState, WorkerId, WorkerState
from heatguard_viz.i18n import level_name, tr
from heatguard_viz.options import Language, OverlayOptions
from heatguard_viz.style import (
    BLACK,
    FALL,
    LAYER_ABBR,
    LEVEL_COLORS,
    TAG,
    WARN,
    WHITE,
    fmt_hms,
    fmt_score,
    risk_color,
)
from heatguard_viz.text import Color, put_text

MIN_VISIBILITY = 0.5


def _scale(image: np.ndarray) -> tuple[int, int]:
    """(font size, line thickness) for this frame height."""
    h = image.shape[0]
    return max(14, h // 34), max(2, h // 400)


def draw_person_box(image: np.ndarray, track: TrackState) -> None:
    _, thick = _scale(image)
    x1, y1, x2, y2 = track.box.as_int_tuple()
    cv2.rectangle(image, (x1, y1), (x2, y2), LEVEL_COLORS[track.level], thick)


def draw_skeleton(image: np.ndarray, track: TrackState) -> None:
    kp = track.keypoints
    if kp is None:
        return
    _, thick = _scale(image)
    pts = kp.points.astype(np.int32)
    vis = kp.visibility >= MIN_VISIBILITY
    for a, b in SKELETON:
        if vis[a] and vis[b]:
            cv2.line(image, tuple(pts[a]), tuple(pts[b]), WHITE, max(1, thick - 1), cv2.LINE_AA)
    color = LEVEL_COLORS[track.level]
    for p, v in zip(pts, vis, strict=True):
        if v:
            cv2.circle(image, tuple(p), thick + 1, color, -1, cv2.LINE_AA)


def draw_tags(image: np.ndarray, track: TrackState) -> None:
    _, thick = _scale(image)
    for tag in track.tags:
        cv2.polylines(image, [tag.corners.astype(np.int32)], True, TAG, thick)


def draw_falls(image: np.ndarray, camera: CameraState, lang: Language = "en") -> None:
    """Raw per-frame fall-model boxes (not confirmed events)."""
    size, thick = _scale(image)
    label = tr(lang, "fall")
    for det in camera.falls:
        x1, y1, x2, y2 = det.box
        cv2.rectangle(image, (x1, y1), (x2, y2), FALL, thick + 1)
        put_text(image, f"{label} {det.confidence:.2f}", x1, y2, lang, size, BLACK, FALL)


def _layer_score(worker: WorkerState, layer: str, lang: Language) -> str:
    return f"{LAYER_ABBR[layer]} {fmt_score(worker.layer_scores.get(layer), lang)}"


def label_lines(
    track: TrackState, worker: WorkerState | None, options: OverlayOptions
) -> list[tuple[str, Color, Color | None]]:
    """Lines above a person's box, top to bottom: (text, fg, bg)."""
    lang = options.lang
    lines: list[tuple[str, Color, Color | None]] = []
    first: list[str] = []
    if options.worker_label:
        first.append(track.worker_id or tr(lang, "unknown"))
    if options.workload:
        text = level_name(lang, track.level)
        if track.intensity is not None:
            text += f" {track.intensity:.2f}"
        if worker is not None:
            text += f" | {_layer_score(worker, 'workload', lang)}"
        first.append(text)
    if first:
        lines.append((" | ".join(first), BLACK, LEVEL_COLORS[track.level]))
    if worker is None:
        return lines
    if options.work_time:
        t = fmt_hms(worker.total_work_seconds)
        score = _layer_score(worker, "work_time", lang)
        lines.append((f"{tr(lang, 'work_time')} {t} | {score}", WHITE, None))
    if options.skin_temp:
        dev = worker.skin_temp_deviation_c
        dev_text = tr(lang, "na") if dev is None else f"{dev:+.1f}°C"
        score = _layer_score(worker, "skin_temp", lang)
        lines.append((f"{tr(lang, 'skin')} {dev_text} | {score}", WHITE, None))
    if options.risk:
        lines.append(
            (
                f"{tr(lang, 'risk')} {fmt_score(worker.risk, lang)}",
                BLACK,
                risk_color(worker.risk.score),
            )
        )
    return lines


def draw_labels(
    image: np.ndarray, track: TrackState, worker: WorkerState | None, options: OverlayOptions
) -> None:
    size, _ = _scale(image)
    x1, y1, _, _ = track.box.as_int_tuple()
    y = y1
    for text, fg, bg in reversed(label_lines(track, worker, options)):
        _, h = put_text(
            image, text, x1, y, options.lang, int(size * 0.8), fg, bg, anchor_bottom=True
        )
        y -= h


def draw_hud(image: np.ndarray, camera: CameraState, options: OverlayOptions) -> None:
    size, _ = _scale(image)
    slow = 0 < camera.analysis_hz < camera.target_hz * 0.75
    text = f"{camera.name}  {camera.analysis_hz:.1f}/{camera.target_hz:g} Hz"
    if slow:
        text += f"  {tr(options.lang, 'too_slow')}"
    if camera.health not in ("live",):
        text += f"  {tr(options.lang, 'stale')} ({camera.health})"
        slow = True
    put_text(image, text, 8, 8, options.lang, size, WARN if slow else WHITE)


def draw_camera(
    image: np.ndarray,
    camera: CameraState,
    workers: Mapping[WorkerId, WorkerState],
    options: OverlayOptions,
) -> np.ndarray:
    """Draw the enabled overlays on a copy of ``image``."""
    out = image.copy()
    for track in camera.tracks:
        if options.person_box:
            draw_person_box(out, track)
        if options.skeleton:
            draw_skeleton(out, track)
        if options.apriltag:
            draw_tags(out, track)
    if options.fall:
        draw_falls(out, camera, options.lang)
    for track in camera.tracks:
        worker = workers.get(track.worker_id) if track.worker_id else None
        draw_labels(out, track, worker, options)
    if options.hud:
        draw_hud(out, camera, options)
    return out
