"""Composited video for HeatGuard: one image with all cameras and the selected information.

Draws onto numpy images only; windows and keyboard handling belong to ``mvp/``.
"""

from heatguard_viz.compositor import Compositor, Layout
from heatguard_viz.options import HOTKEYS, LANGUAGES, OVERLAY_NAMES, OverlayOptions
from heatguard_viz.recorder import VideoSink

__version__ = "0.1.0"

__all__ = [
    "HOTKEYS",
    "LANGUAGES",
    "OVERLAY_NAMES",
    "Compositor",
    "Layout",
    "OverlayOptions",
    "VideoSink",
]
