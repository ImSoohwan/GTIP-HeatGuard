"""AprilTag detection and printable tag generation."""

from heatguard_vision.apriltag.detector import (
    ARUCO_DICTIONARIES,
    AprilTagConfig,
    AprilTagDetector,
    PixelRegion,
    TagFamily,
    head_region,
    pick_tag_for_person,
)
from heatguard_vision.apriltag.generate import (
    PrintableTag,
    layout_pages,
    render_printable,
    render_tag,
)

__all__ = [
    "ARUCO_DICTIONARIES",
    "AprilTagConfig",
    "AprilTagDetector",
    "PixelRegion",
    "PrintableTag",
    "TagFamily",
    "head_region",
    "layout_pages",
    "pick_tag_for_person",
    "render_printable",
    "render_tag",
]
