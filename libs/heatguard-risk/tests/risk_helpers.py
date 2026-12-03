"""Synthetic poses and samples for the risk tests (no models)."""

import numpy as np

from heatguard_core import BBox, Joint, Keypoints, TrackKey, WorkloadLevel
from heatguard_risk.layers.workload import TrackWorkload

BOX = BBox(100, 100, 200, 400)  # body height 300 px

# Standing person inside BOX, rows follow Joint
STANDING = np.array(
    [
        [130, 160],  # L shoulder
        [170, 160],  # R shoulder
        [125, 220],  # L elbow
        [175, 220],  # R elbow
        [125, 270],  # L wrist
        [175, 270],  # R wrist
        [135, 260],  # L hip
        [165, 260],  # R hip
        [135, 330],  # L knee
        [165, 330],  # R knee
        [135, 395],  # L ankle
        [165, 395],  # R ankle
    ],
    np.float64,
)


def pose(
    points: np.ndarray = STANDING, dx: float = 0.0, hidden: tuple[Joint, ...] = ()
) -> Keypoints:
    p = points.copy()
    p[:, 0] += dx
    vis = np.ones(len(p))
    vis[list(hidden)] = 0.0
    return Keypoints(p, vis)


def waving(step: int, amplitude: float = 30.0) -> Keypoints:
    """Both wrists move up and down by ``amplitude`` px every frame."""
    p = STANDING.copy()
    offset = amplitude if step % 2 else 0.0
    p[[Joint.L_WRIST, Joint.R_WRIST], 1] -= offset
    return pose(p)


def shifted(box: BBox, dx: float) -> BBox:
    return BBox(box.x1 + dx, box.y1, box.x2 + dx, box.y2)


def sample(
    cam: str, track: int, t: float, level: WorkloadLevel | None, box: BBox = BOX
) -> TrackWorkload:
    return TrackWorkload(TrackKey(cam, track), t, box, None, None, level)
