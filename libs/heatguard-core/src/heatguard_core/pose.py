"""Body joints used by HeatGuard and the keypoint container passed between packages.

Only 12 of MediaPipe's 33 landmarks are used (shoulders, elbows, wrists, hips, knees, ankles).
The mapping to MediaPipe landmark indices lives in ``heatguard_vision.pose``.
"""

from dataclasses import dataclass
from enum import IntEnum

import numpy as np


class Joint(IntEnum):
    """Row index of each joint in :attr:`Keypoints.points`."""

    L_SHOULDER = 0
    R_SHOULDER = 1
    L_ELBOW = 2
    R_ELBOW = 3
    L_WRIST = 4
    R_WRIST = 5
    L_HIP = 6
    R_HIP = 7
    L_KNEE = 8
    R_KNEE = 9
    L_ANKLE = 10
    R_ANKLE = 11


NUM_JOINTS = len(Joint)

SKELETON: tuple[tuple[Joint, Joint], ...] = (
    (Joint.L_SHOULDER, Joint.R_SHOULDER),
    (Joint.L_SHOULDER, Joint.L_ELBOW),
    (Joint.L_ELBOW, Joint.L_WRIST),
    (Joint.R_SHOULDER, Joint.R_ELBOW),
    (Joint.R_ELBOW, Joint.R_WRIST),
    (Joint.L_SHOULDER, Joint.L_HIP),
    (Joint.R_SHOULDER, Joint.R_HIP),
    (Joint.L_HIP, Joint.R_HIP),
    (Joint.L_HIP, Joint.L_KNEE),
    (Joint.L_KNEE, Joint.L_ANKLE),
    (Joint.R_HIP, Joint.R_KNEE),
    (Joint.R_KNEE, Joint.R_ANKLE),
)
"""Bones drawn by the skeleton overlay."""


@dataclass(frozen=True, slots=True, eq=False)
class Keypoints:
    """Pose of one person in frame pixels.

    ``points`` has shape (12, 2) as (x, y); ``visibility`` has shape (12,) in [0, 1].
    Rows follow :class:`Joint`.
    """

    points: np.ndarray
    visibility: np.ndarray

    def __post_init__(self) -> None:
        if np.shape(self.points) != (NUM_JOINTS, 2):
            raise ValueError(f"points must have shape ({NUM_JOINTS}, 2)")
        if np.shape(self.visibility) != (NUM_JOINTS,):
            raise ValueError(f"visibility must have shape ({NUM_JOINTS},)")

    def visible(self, min_visibility: float) -> np.ndarray:
        """Boolean mask of joints whose visibility is at least ``min_visibility``."""
        return np.asarray(self.visibility) >= min_visibility
