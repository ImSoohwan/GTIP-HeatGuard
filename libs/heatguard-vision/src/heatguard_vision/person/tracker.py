"""Person detection + tracking (YOLO + ByteTrack).

Track IDs are only meaningful within one camera, so every camera needs its own tracker instance.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from heatguard_core import BBox

PERSON_CLASS_ID = 0  # COCO "person"


@dataclass(frozen=True, slots=True)
class PersonTrack:
    track_id: int
    box: BBox
    confidence: float


class PersonTracker(Protocol):
    def track(self, image: np.ndarray) -> list[PersonTrack]:
        """Persons in a BGR frame. IDs stay stable while a person remains tracked."""
        ...


@dataclass(frozen=True, slots=True)
class PersonTrackerConfig:
    model: str = "yolo11n.pt"
    """Weights file name inside the models folder (or an absolute path)."""
    confidence: float = 0.3
    image_size: int = 960
    """Longest side fed to YOLO (see :func:`inference_size`)."""
    upscale_small_frames: bool = False
    """Enlarge frames smaller than ``image_size``. Finds slightly more small, distant persons
    (~5% on a 640x480 test clip) at ~2x the YOLO time, so it is off by default."""
    tracker: str = "bytetrack.yaml"
    """Ultralytics tracker config."""


def inference_size(
    frame_shape: tuple[int, ...], image_size: int, upscale: bool = False, stride: int = 32
) -> int:
    """YOLO input size: ``image_size``, but by default not larger than the frame (rounded up to
    the stride). Enlarging a 640x480 frame to 960 roughly doubles the YOLO time."""
    if upscale:
        return image_size
    longest = max(frame_shape[0], frame_shape[1])
    return min(image_size, -(-longest // stride) * stride)


class YoloPersonTracker:
    def __init__(self, model_path: Path, config: PersonTrackerConfig | None = None) -> None:
        if not model_path.is_file():
            # Do not let ultralytics silently download a different file.
            raise FileNotFoundError(
                f"person model not found: {model_path} (run scripts/fetch_models.py)"
            )
        from ultralytics import YOLO  # heavy import, only when a real tracker is built

        self._config = config or PersonTrackerConfig()
        self._model = YOLO(str(model_path))

    def track(self, image: np.ndarray) -> list[PersonTrack]:
        cfg = self._config
        result = self._model.track(
            image,
            persist=True,
            classes=[PERSON_CLASS_ID],
            conf=cfg.confidence,
            imgsz=inference_size(image.shape, cfg.image_size, cfg.upscale_small_frames),
            tracker=cfg.tracker,
            verbose=False,
        )[0]
        boxes = result.boxes
        if boxes is None or boxes.id is None:
            return []
        xyxy = boxes.xyxy.cpu().numpy()
        ids = boxes.id.int().cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        return [
            PersonTrack(int(i), BBox.from_xyxy(b), float(c))
            for i, b, c in zip(ids, xyxy, conf, strict=True)
        ]
