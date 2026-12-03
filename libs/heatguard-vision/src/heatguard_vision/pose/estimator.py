"""Pose estimation with MediaPipe PoseLandmarker.

The person box is cropped with padding, upscaled if small, and run in IMAGE mode. (VIDEO mode
assumes one continuous person stream, which does not fit crops of several people in turn.)
MediaPipe instances must not be shared between threads: create one per camera.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import cv2
import numpy as np

from heatguard_core import NUM_JOINTS, BBox, Keypoints

MEDIAPIPE_LANDMARKS: tuple[int, ...] = (11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28)
"""MediaPipe landmark index for each :class:`heatguard_core.Joint`, in order."""

assert len(MEDIAPIPE_LANDMARKS) == NUM_JOINTS


class PoseEstimator(Protocol):
    def estimate(self, image: np.ndarray, box: BBox) -> Keypoints | None:
        """Pose of the person inside ``box`` in frame pixels, or None if not found."""
        ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class PoseConfig:
    model: str = "pose_landmarker_lite.task"
    padding: float = 0.2
    """Crop margin around the person box, as a fraction of its width/height."""
    min_crop_height: int = 256
    """Crops shorter than this are upscaled before inference."""
    min_detection_confidence: float = 0.3
    min_presence_confidence: float = 0.3


@dataclass(frozen=True, slots=True)
class CropRegion:
    x1: int
    y1: int
    x2: int
    y2: int
    scale: float
    """Upscale factor applied to the crop before inference."""


def crop_region(box: BBox, frame_shape: tuple[int, ...], config: PoseConfig) -> CropRegion | None:
    """Padded crop around ``box`` clipped to the frame, plus the upscale factor to use."""
    height, width = frame_shape[:2]
    pad_x, pad_y = box.width * config.padding, box.height * config.padding
    x1, y1 = int(max(0, box.x1 - pad_x)), int(max(0, box.y1 - pad_y))
    x2, y2 = int(min(width, box.x2 + pad_x)), int(min(height, box.y2 + pad_y))
    if x2 <= x1 or y2 <= y1:
        return None
    crop_h = y2 - y1
    scale = config.min_crop_height / crop_h if crop_h < config.min_crop_height else 1.0
    return CropRegion(x1, y1, x2, y2, scale)


class MediaPipePoseEstimator:
    def __init__(self, model_path: Path, config: PoseConfig | None = None) -> None:
        if not model_path.is_file():
            raise FileNotFoundError(
                f"pose model not found: {model_path} (run scripts/fetch_models.py)"
            )
        import mediapipe as mp  # heavy import, only when a real estimator is built

        self._mp = mp
        self._config = config or PoseConfig()
        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_poses=1,
            min_pose_detection_confidence=self._config.min_detection_confidence,
            min_pose_presence_confidence=self._config.min_presence_confidence,
        )
        self._landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)

    def estimate(self, image: np.ndarray, box: BBox) -> Keypoints | None:
        region = crop_region(box, image.shape, self._config)
        if region is None:
            return None
        crop = image[region.y1 : region.y2, region.x1 : region.x2]
        crop_h, crop_w = crop.shape[:2]
        if region.scale != 1.0:
            size = (int(crop_w * region.scale), int(crop_h * region.scale))
            crop = cv2.resize(crop, size, interpolation=cv2.INTER_CUBIC)
        rgb = np.ascontiguousarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        result = self._landmarker.detect(
            self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        )
        if not result.pose_landmarks:
            return None
        landmarks = result.pose_landmarks[0]
        # Landmarks are normalized to the (resized) crop; map them back to frame pixels.
        points = np.array(
            [
                [region.x1 + landmarks[i].x * crop_w, region.y1 + landmarks[i].y * crop_h]
                for i in MEDIAPIPE_LANDMARKS
            ],
            np.float32,
        )
        visibility = np.array([landmarks[i].visibility for i in MEDIAPIPE_LANDMARKS], np.float32)
        return Keypoints(points, visibility)

    def close(self) -> None:
        self._landmarker.close()
