"""Camera workload inference adapted from work_intensity.zip."""

import math
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

MODEL_VERSION = "yolo11n-mediapipe-lite-motion-v1"
ANALYSIS_RATE = 6.0
MOTION_WINDOW = 2.0
JOINTS = (11, 12, 13, 14, 15, 16, 23, 24, 25, 26, 27, 28)


@dataclass
class MotionState:
    first_seen: float
    previous_time: float | None = None
    points: np.ndarray | None = None
    visibility: np.ndarray | None = None
    history: deque[tuple[float, float]] = field(default_factory=deque)

    def update(
        self, time: float, points: np.ndarray, visibility: np.ndarray, height: float
    ) -> float | None:
        if self.previous_time is not None and self.points is not None:
            elapsed = time - self.previous_time
            if elapsed <= 0:
                return self.score(time)
            if elapsed <= 1.0:
                alpha = 1 - math.exp(-elapsed / 0.08)
                points = alpha * points + (1 - alpha) * self.points
                visible = (visibility >= 0.5) & (self.visibility >= 0.5)
                if visible.sum() >= 4:
                    displacement = np.linalg.norm(
                        points[visible] - self.points[visible], axis=1
                    ) / max(height, 1.0)
                    displacement[displacement < 0.015] = 0.0
                    self.history.append((time, float(displacement.mean() / elapsed)))
        self.previous_time = time
        self.points = points
        self.visibility = visibility
        return self.score(time)

    def score(self, time: float) -> float | None:
        while self.history and time - self.history[0][0] > MOTION_WINDOW:
            self.history.popleft()
        if not self.history or time - self.first_seen < MOTION_WINDOW / 2:
            return None
        return sum(value for _, value in self.history) / len(self.history)


@dataclass(frozen=True, slots=True)
class TrackIntensity:
    track_id: int
    box: tuple[float, float, float, float]
    score: float | None


class WorkIntensityModel:
    def __init__(self, detector_path: Path, pose_path: Path) -> None:
        import mediapipe as mp
        from ultralytics import YOLO

        self._mp = mp
        self._detector = YOLO(detector_path)
        vision = mp.tasks.vision
        self._pose = vision.PoseLandmarker.create_from_options(
            vision.PoseLandmarkerOptions(
                base_options=mp.tasks.BaseOptions(model_asset_path=str(pose_path)),
                running_mode=vision.RunningMode.IMAGE,
                min_pose_detection_confidence=0.3,
                min_pose_presence_confidence=0.3,
            )
        )
        self._tracks: dict[int, tuple[float, MotionState]] = {}

    def score(self, frame: np.ndarray, time: float) -> float | None:
        return max(
            (track.score for track in self.observe(frame, time) if track.score is not None),
            default=None,
        )

    def observe(self, frame: np.ndarray, time: float) -> list[TrackIntensity]:
        self._tracks = {
            track: state for track, state in self._tracks.items() if time - state[0] <= 2.0
        }
        boxes = self._detector.track(
            frame,
            persist=True,
            classes=[0],
            conf=0.3,
            imgsz=960,
            tracker="bytetrack.yaml",
            verbose=False,
        )[0].boxes
        if boxes is None or boxes.id is None:
            return []
        observations = []
        for track, box in zip(boxes.id.int().tolist(), boxes.xyxy.tolist(), strict=True):
            last_seen, state = self._tracks.get(track, (time, MotionState(time)))
            if time - last_seen > 1.0:
                state.previous_time = None
            self._tracks[track] = (time, state)
            landmarks = self._landmarks(frame, box)
            score = (
                state.update(time, *landmarks, box[3] - box[1])
                if landmarks is not None
                else state.score(time)
            )
            observations.append(TrackIntensity(track, tuple(box), score))
        return observations

    def _landmarks(
        self, frame: np.ndarray, box: list[float]
    ) -> tuple[np.ndarray, np.ndarray] | None:
        height, width = frame.shape[:2]
        x1, y1, x2, y2 = box
        pad_x, pad_y = 0.2 * (x2 - x1), 0.2 * (y2 - y1)
        left, top = int(max(0, x1 - pad_x)), int(max(0, y1 - pad_y))
        right, bottom = int(min(width, x2 + pad_x)), int(min(height, y2 + pad_y))
        if right <= left or bottom <= top:
            return None
        crop = frame[top:bottom, left:right]
        crop_height, crop_width = crop.shape[:2]
        if crop_height < 256:
            crop = cv2.resize(
                crop,
                (max(1, int(crop_width * 256 / crop_height)), 256),
                interpolation=cv2.INTER_CUBIC,
            )
        rgb = cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)
        result = self._pose.detect(self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb))
        if not result.pose_landmarks:
            return None
        joints = [result.pose_landmarks[0][index] for index in JOINTS]
        points = np.array(
            [(left + joint.x * crop_width, top + joint.y * crop_height) for joint in joints],
            dtype=np.float32,
        )
        visibility = np.array([joint.visibility for joint in joints], dtype=np.float32)
        return points, visibility

    def close(self) -> None:
        self._pose.close()
