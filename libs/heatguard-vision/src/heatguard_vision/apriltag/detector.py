"""AprilTag detection with OpenCV's aruco module.

pupil-apriltags is not used: with several camera threads plus a GUI it crashed with memory
errors, while detection rates were identical in side-by-side tests.
Create one detector per camera thread.
"""

from dataclasses import dataclass
from typing import Literal

import cv2
import numpy as np

from heatguard_core import BBox, TagRead

type TagFamily = Literal["tag36h11", "tag36h10", "tag25h9", "tag16h5"]

ARUCO_DICTIONARIES: dict[str, int] = {
    "tag36h11": cv2.aruco.DICT_APRILTAG_36h11,
    "tag36h10": cv2.aruco.DICT_APRILTAG_36h10,
    "tag25h9": cv2.aruco.DICT_APRILTAG_25h9,
    "tag16h5": cv2.aruco.DICT_APRILTAG_16h5,
}


@dataclass(frozen=True, slots=True)
class AprilTagConfig:
    family: TagFamily = "tag36h11"
    head_fraction: float = 0.4
    """Head search region: from above the box top down to this fraction of the box height."""
    head_margin: float = 0.15
    """Extra margin around the head region, as a fraction of the box width/height."""
    min_crop_px: int = 240
    """Crops whose short side is smaller are upscaled, so small tags still resolve."""


@dataclass(frozen=True, slots=True)
class PixelRegion:
    x1: int
    y1: int
    x2: int
    y2: int


def head_region(box: BBox, frame_shape: tuple[int, ...], config: AprilTagConfig) -> PixelRegion:
    """Region around the head of a person box (helmet tags), clipped to the frame."""
    height, width = frame_shape[:2]
    mx, my = config.head_margin * box.width, config.head_margin * box.height
    return PixelRegion(
        int(max(0, box.x1 - mx)),
        int(max(0, box.y1 - my)),
        int(min(width, box.x2 + mx)),
        int(min(height, box.y1 + config.head_fraction * box.height)),
    )


class AprilTagDetector:
    def __init__(self, config: AprilTagConfig | None = None) -> None:
        self.config = config or AprilTagConfig()
        dictionary = cv2.aruco.getPredefinedDictionary(ARUCO_DICTIONARIES[self.config.family])
        params = cv2.aruco.DetectorParameters()
        params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_APRILTAG
        self._detector = cv2.aruco.ArucoDetector(dictionary, params)

    def detect(self, image: np.ndarray) -> list[TagRead]:
        """All tags in a whole frame."""
        return self.detect_in_region(image, PixelRegion(0, 0, image.shape[1], image.shape[0]))

    def detect_on_head(self, image: np.ndarray, person_box: BBox) -> list[TagRead]:
        """Tags in the head region of one person."""
        return self.detect_in_region(image, head_region(person_box, image.shape, self.config))

    def detect_in_region(self, image: np.ndarray, region: PixelRegion) -> list[TagRead]:
        crop = image[region.y1 : region.y2, region.x1 : region.x2]
        if crop.size == 0:
            return []
        gray = crop if crop.ndim == 2 else cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        scale = 1.0
        short_side = min(gray.shape[:2])
        if short_side < self.config.min_crop_px:
            scale = self.config.min_crop_px / short_side
            gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        corners, ids, _ = self._detector.detectMarkers(gray)
        if ids is None:
            return []
        offset = np.array([region.x1, region.y1], np.float32)
        return [
            TagRead(int(tag_id), c.reshape(4, 2) / scale + offset, self.config.family)
            for c, tag_id in zip(corners, ids.flatten(), strict=True)
        ]


def pick_tag_for_person(tags: list[TagRead], person_box: BBox) -> TagRead | None:
    """If several tags are in a head region, the one horizontally closest to the box center."""
    if not tags:
        return None
    cx = person_box.center[0]
    return min(tags, key=lambda tag: abs(tag.center[0] - cx))
