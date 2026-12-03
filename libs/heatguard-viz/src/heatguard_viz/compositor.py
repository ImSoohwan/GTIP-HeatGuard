"""One composited video frame: header + camera mosaic + worker panel, from a SceneState."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from heatguard_core import CameraId, SceneState
from heatguard_viz.i18n import tr
from heatguard_viz.mosaic import mosaic
from heatguard_viz.options import OverlayOptions
from heatguard_viz.overlays import draw_camera, draw_header, draw_panel
from heatguard_viz.style import GRAY
from heatguard_viz.text import put_text


@dataclass(frozen=True, slots=True)
class Layout:
    cell: tuple[int, int] = (960, 540)
    """Size (width, height) of one camera cell in the mosaic."""
    header_height: int = 44
    panel_width: int = 520


class Compositor:
    """Draws only; never opens windows. ``options`` may be replaced at any time."""

    def __init__(self, options: OverlayOptions | None = None, layout: Layout | None = None):
        self.options = options or OverlayOptions()
        self.layout = layout or Layout()

    def render(
        self,
        frames: Mapping[CameraId, np.ndarray | None],
        scene: SceneState,
        show_help: bool = False,
    ) -> np.ndarray:
        """``frames``: the latest analyzed frame of every camera in ``scene.cameras``."""
        opts, lay = self.options, self.layout
        workers = {w.worker_id: w for w in scene.workers}
        cells = []
        for camera in scene.cameras:
            frame = frames.get(camera.camera_id)
            if frame is None:
                cells.append(self._blank(camera.name))
            else:
                cells.append(draw_camera(frame, camera, workers, opts))
        if not cells:
            cells.append(self._blank(""))
        body = mosaic(cells, lay.cell)

        if opts.panel:
            panel = np.empty((body.shape[0], lay.panel_width, 3), np.uint8)
            draw_panel(panel, scene, opts)
            body = np.hstack([body, panel])
        header = np.empty((lay.header_height, body.shape[1], 3), np.uint8)
        draw_header(header, scene, opts, show_help)
        return np.vstack([header, body])

    def _blank(self, name: str) -> np.ndarray:
        w, h = self.layout.cell
        image = np.zeros((h, w, 3), np.uint8)
        put_text(
            image, f"{name}  {tr(self.options.lang, 'stale')}", 10, 10, self.options.lang, 24, GRAY
        )
        return image
