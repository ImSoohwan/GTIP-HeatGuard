"""Camera and video sources."""

from heatguard_vision.camera.pacer import RatePacer
from heatguard_vision.camera.source import (
    CameraConfig,
    CameraInfo,
    FileFrameReader,
    Frame,
    FrameSource,
    LiveFrameReader,
    is_file_source,
    list_cameras,
    open_source,
)

__all__ = [
    "CameraConfig",
    "CameraInfo",
    "FileFrameReader",
    "Frame",
    "FrameSource",
    "LiveFrameReader",
    "RatePacer",
    "is_file_source",
    "list_cameras",
    "open_source",
]
