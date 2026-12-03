"""Joint motion -> work intensity (body heights per second) for one tracked person.

Motion is split into two parts that are weighted differently, so that moving from place to
place (walking) counts less than working with the arms and legs:

* body center = middle of both hips (else middle of both shoulders, else the box center)
* whole-body motion = |center displacement| / body height
* limb motion = mean over visible limbs of |change of (joint - center)| / body height
  (10 joints: everything except the hips)
* displacements below ``deadband`` body heights are treated as jitter and set to 0
* motion = (w * whole-body + (1 - w) * limb) / dt, with ``w = body_weight``
* intensity = mean motion over the last ``window_s`` seconds

Joint positions are smoothed with a time-based EMA, ``alpha = 1 - exp(-dt / smooth_tau_s)``.
When the kind of center changes (hip -> shoulder -> box) the center jumps, so that one step is
not measured.

Ported from the legacy work-intensity app; default values are the legacy defaults, tuned at an
analysis rate of 6 Hz.
"""

import math
from collections import deque
from dataclasses import dataclass, replace
from typing import Literal

import numpy as np

from heatguard_core import BBox, Joint, Keypoints

type CenterKind = Literal["hip", "shoulder", "box"]

_SHOULDERS = [Joint.L_SHOULDER, Joint.R_SHOULDER]
_HIPS = [Joint.L_HIP, Joint.R_HIP]
_LIMBS = [j for j in Joint if j not in _HIPS]


@dataclass(frozen=True, slots=True)
class MotionConfig:
    body_weight: float = 0.2
    """Weight of whole-body motion (0-1). Limb motion gets ``1 - body_weight``."""
    window_s: float = 2.0
    """Averaging window of the intensity."""
    smooth_tau_s: float = 0.08
    """Time constant of the joint smoothing."""
    deadband: float = 0.015
    """Displacements below this many body heights are ignored (jitter)."""
    min_visibility: float = 0.5
    """Joints less visible than this are not used."""
    min_limbs: int = 3
    """Limb motion needs at least this many joints visible in both frames."""

    def __post_init__(self) -> None:
        if not 0.0 <= self.body_weight <= 1.0:
            raise ValueError("body_weight must be within [0, 1]")
        if self.window_s <= 0 or self.smooth_tau_s <= 0:
            raise ValueError("window_s and smooth_tau_s must be positive")
        if self.deadband < 0 or not 0.0 <= self.min_visibility <= 1.0 or self.min_limbs < 1:
            raise ValueError("invalid deadband, min_visibility or min_limbs")

    def with_body_weight(self, body_weight: float) -> "MotionConfig":
        return replace(self, body_weight=min(1.0, max(0.0, body_weight)))


def body_center(
    keypoints: Keypoints, box: BBox, min_visibility: float
) -> tuple[np.ndarray, CenterKind]:
    vis = keypoints.visibility
    if (vis[_HIPS] >= min_visibility).all():
        return keypoints.points[_HIPS].mean(axis=0), "hip"
    if (vis[_SHOULDERS] >= min_visibility).all():
        return keypoints.points[_SHOULDERS].mean(axis=0), "shoulder"
    return np.array(box.center, np.float64), "box"


class MotionState:
    """Motion history of one tracked person (one track in one camera)."""

    def __init__(self) -> None:
        self._prev: Keypoints | None = None
        self._prev_t: float | None = None
        self._prev_center: np.ndarray | None = None
        self._prev_kind: CenterKind | None = None
        self._history: deque[tuple[float, float]] = deque()  # (t, motion)
        self.first_seen: float | None = None

    def update(self, t: float, keypoints: Keypoints, box: BBox, config: MotionConfig) -> Keypoints:
        """Add a pose at time ``t``; returns the smoothed pose (for drawing)."""
        if self.first_seen is None:
            self.first_seen = t
        prev, prev_t = self._prev, self._prev_t
        points = keypoints.points.astype(np.float64)
        if prev is not None and prev_t is not None and t > prev_t:
            alpha = 1.0 - math.exp(-(t - prev_t) / config.smooth_tau_s)
            points = alpha * points + (1 - alpha) * prev.points
        smoothed = Keypoints(points, keypoints.visibility)
        center, kind = body_center(smoothed, box, config.min_visibility)

        if (
            prev is not None
            and prev_t is not None
            and t > prev_t
            and kind == self._prev_kind
            and self._prev_center is not None
        ):
            motion = self._motion(smoothed, center, prev, self._prev_center, box, config)
            if motion is not None:
                self._history.append((t, motion / (t - prev_t)))

        self._prev, self._prev_t = smoothed, t
        self._prev_center, self._prev_kind = center, kind
        return smoothed

    @staticmethod
    def _motion(
        now: Keypoints,
        center: np.ndarray,
        prev: Keypoints,
        prev_center: np.ndarray,
        box: BBox,
        config: MotionConfig,
    ) -> float | None:
        height = max(box.height, 1.0)
        body = float(np.linalg.norm(center - prev_center)) / height
        if body < config.deadband:
            body = 0.0
        limbs = [
            j
            for j in _LIMBS
            if now.visibility[j] >= config.min_visibility
            and prev.visibility[j] >= config.min_visibility
        ]
        if len(limbs) < config.min_limbs:
            return None
        rel_now = now.points[limbs] - center
        rel_prev = prev.points[limbs] - prev_center
        d = np.linalg.norm(rel_now - rel_prev, axis=1) / height
        d[d < config.deadband] = 0.0
        w = config.body_weight
        return w * body + (1 - w) * float(d.mean())

    def no_pose(self, t: float) -> None:
        """A frame without a pose: keep the reference and the running average."""
        if self.first_seen is None:
            self.first_seen = t

    def reset_reference(self) -> None:
        """After a short occlusion: do not count the jump to the new position as motion."""
        self._prev = self._prev_t = self._prev_center = self._prev_kind = None

    def intensity(self, t: float, config: MotionConfig) -> float | None:
        """Mean motion over the last ``window_s``; None until half a window has been seen."""
        while self._history and t - self._history[0][0] > config.window_s:
            self._history.popleft()
        if (
            not self._history
            or self.first_seen is None
            or t - self.first_seen < config.window_s * 0.5
        ):
            return None
        return float(np.mean([m for _, m in self._history]))
