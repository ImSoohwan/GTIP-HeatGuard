"""Fall-detection model adapter (YOLO, 2 classes; class 0 = fall).

Only the per-frame model call lives here. Confirmation over time and alerting are owned by
Shaun's ``apps/worker`` (``TrackFallConfirmation``, EventStore); this adapter returns the same
:class:`~heatguard_core.Detection` shape so its output can be compared with, or fed into, it.
Used here for the ``fall`` overlay and ``mvp/run_fall.py``.

Training data: Roboflow Universe "fall down" datasets by heartbroker, Jucy and white
(CC BY 4.0), see ``scripts/train_fall.py``.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import numpy as np

from heatguard_core import Detection

FALL_CLASS_ID = 0
"""Class id of "fall" in the legacy weights (dataset class names are just "0" and "1")."""


class FallModel(Protocol):
    def detect(self, image: np.ndarray) -> list[Detection]:
        """All detections (every class) in a BGR frame."""
        ...


@dataclass(frozen=True, slots=True)
class FallConfig:
    model: str = "mixed_100_epoch_09072026.pt"
    """Weights file name inside the models folder (or an absolute path). Not public: copy it
    into the models folder manually. Default = the legacy detect_fall.py weights."""
    confidence: float = 0.75
    """Legacy default threshold."""
    fall_class_id: int = FALL_CLASS_ID
    image_size: int = 640
    """YOLO input size (the weights were trained at 640)."""

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be in [0, 1]")


def fall_detections(
    detections: list[Detection], fall_class_id: int = FALL_CLASS_ID
) -> list[Detection]:
    """Only the "fall" class."""
    return [d for d in detections if d.class_id == fall_class_id]


class YoloFallModel:
    """Ultralytics YOLO fall detector. Stateless per frame, but keep one instance per thread."""

    def __init__(self, model_path: Path, config: FallConfig | None = None) -> None:
        if not model_path.is_file():
            raise FileNotFoundError(
                f"fall model not found: {model_path} (copy the weights into the models folder)"
            )
        from ultralytics import YOLO  # heavy import, only when a real model is built

        self.config = config or FallConfig()
        self._model = YOLO(str(model_path))

    def detect(self, image: np.ndarray) -> list[Detection]:
        cfg = self.config
        result = self._model.predict(
            image, conf=cfg.confidence, imgsz=cfg.image_size, verbose=False
        )[0]
        boxes = result.boxes
        if boxes is None or len(boxes) == 0:
            return []
        xyxy = boxes.xyxy.cpu().numpy().round().astype(int)
        cls = boxes.cls.int().cpu().numpy()
        conf = boxes.conf.cpu().numpy()
        return [
            Detection(None, int(c), float(p), (int(b[0]), int(b[1]), int(b[2]), int(b[3])))
            for b, c, p in zip(xyxy, cls, conf, strict=True)
        ]

    def detect_falls(self, image: np.ndarray) -> list[Detection]:
        return fall_detections(self.detect(image), self.config.fall_class_id)
