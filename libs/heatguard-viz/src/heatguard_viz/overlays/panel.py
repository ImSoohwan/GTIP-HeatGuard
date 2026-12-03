"""Overlays outside the camera images: the header bar and the worker side panel."""

from datetime import datetime

import numpy as np

from heatguard_core import LayerName, SceneState, ScoreStatus, WorkerState
from heatguard_viz.i18n import level_name, tr
from heatguard_viz.options import OverlayOptions
from heatguard_viz.style import (
    BLACK,
    DUMMY,
    GRAY,
    LAYER_ABBR,
    LEVEL_COLORS,
    PANEL_BG,
    WHITE,
    fmt_hms,
    fmt_score,
    risk_color,
)
from heatguard_viz.text import put_text, text_size

SCORE_ORDER = (LayerName.WORKLOAD, LayerName.WORK_TIME, LayerName.SKIN_TEMP, LayerName.WBGT)


def draw_header(
    image: np.ndarray, scene: SceneState, options: OverlayOptions, show_help: bool = False
) -> None:
    """Fills ``image`` (the header strip): title, site WBGT, clock, optional key help."""
    image[:] = PANEL_BG
    h = image.shape[0]
    size = max(14, int(h * 0.5))
    lang = options.lang
    x = 10
    y = (h - text_size("Hg", lang, size)[1]) // 2
    w, _ = put_text(image, tr(lang, "title"), x, y, lang, size, WHITE, PANEL_BG)
    x += w + 24
    if options.wbgt:
        site = scene.site
        if site.wbgt_c is None:
            text, bg = f"WBGT {tr(lang, 'na')}", GRAY
        else:
            text, bg = f"WBGT {site.wbgt_c:.1f}°C", WHITE
        w, _ = put_text(image, text, x, y, lang, size, BLACK, bg)
        x += w + 8
        if site.wbgt_status is ScoreStatus.DUMMY:
            w, _ = put_text(image, tr(lang, "dummy"), x, y, lang, size, BLACK, DUMMY)
            x += w + 8
    if show_help:
        put_text(image, tr(lang, "help"), x + 16, y, lang, int(size * 0.8), GRAY, PANEL_BG)
    clock = _local_time(scene.observed_at)
    cw, _ = text_size(clock, lang, size)
    put_text(image, clock, image.shape[1] - cw - 10, y, lang, size, WHITE, PANEL_BG)


def _local_time(t: datetime) -> str:
    return t.astimezone().strftime("%H:%M:%S")


def _where(worker: WorkerState, options: OverlayOptions) -> str:
    if worker.visible:
        return ", ".join(worker.camera_ids) or "-"
    return tr(options.lang, "absent", t=fmt_hms(worker.absent_s))


def worker_rows(worker: WorkerState, options: OverlayOptions) -> list[str]:
    """Two text lines describing one worker in the panel."""
    lang = options.lang
    session_no = worker.session_id.rsplit("/", 1)[-1]
    level = level_name(lang, worker.level) if worker.visible else "-"
    scores = "  ".join(
        f"{LAYER_ABBR[name.value]} {fmt_score(worker.layer_scores.get(name), lang)}"
        for name in SCORE_ORDER
    )
    return [
        f"{worker.worker_id} #{session_no}  {_where(worker, options)}",
        f"{level}  {fmt_hms(worker.total_work_seconds)}  {scores}",
    ]


def draw_panel(image: np.ndarray, scene: SceneState, options: OverlayOptions) -> None:
    """Fills ``image`` (the side panel) with one block per worker."""
    image[:] = PANEL_BG
    lang = options.lang
    width = image.shape[1]
    size = max(13, min(24, width // 24))
    y = 10
    if not scene.workers:
        put_text(image, tr(lang, "no_workers"), 10, y, lang, size, GRAY, PANEL_BG)
        return
    for worker in scene.workers:
        if y > image.shape[0] - 2 * size:
            break
        first, second = worker_rows(worker, options)
        fg = WHITE if worker.visible else GRAY
        _, h = put_text(
            image,
            first,
            10,
            y,
            lang,
            size,
            BLACK,
            LEVEL_COLORS[worker.level] if worker.visible else GRAY,
        )
        if options.risk:
            risk = f"{tr(lang, 'risk')} {fmt_score(worker.risk, lang)}"
            rw, _ = text_size(risk, lang, size)
            put_text(
                image, risk, width - rw - 10, y, lang, size, BLACK, risk_color(worker.risk.score)
            )
        y += h + 2
        _, h = put_text(image, second, 10, y, lang, int(size * 0.85), fg, PANEL_BG)
        y += h + 10
