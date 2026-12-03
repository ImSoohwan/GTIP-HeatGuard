"""Minimal drawing for the MVP demos (temporary: replaced by heatguard-viz in Phase 5)."""

import cv2
import numpy as np

from heatguard_core import SKELETON, BBox, Keypoints, WorkloadLevel

LEVEL_COLORS: dict[WorkloadLevel | None, tuple[int, int, int]] = {
    WorkloadLevel.LIGHT: (80, 200, 80),
    WorkloadLevel.MODERATE: (0, 190, 255),
    WorkloadLevel.HEAVY: (50, 50, 230),
    None: (170, 170, 170),  # still measuring
}
WHITE = (255, 255, 255)
ORANGE = (0, 160, 255)
FONT = cv2.FONT_HERSHEY_SIMPLEX


def level_text(level: WorkloadLevel | None) -> str:
    return "measuring" if level is None else level.value


def fmt_hms(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 3600:02d}:{s % 3600 // 60:02d}:{s % 60:02d}"


def draw_person(
    image: np.ndarray,
    box: BBox,
    label: str,
    color: tuple[int, int, int],
    keypoints: Keypoints | None = None,
    min_visibility: float = 0.5,
) -> None:
    x1, y1, x2, y2 = box.as_int_tuple()
    cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
    cv2.putText(image, label, (x1, max(18, y1 - 8)), FONT, 0.6, color, 2, cv2.LINE_AA)
    if keypoints is None:
        return
    pts = keypoints.points.astype(np.int32)
    vis = keypoints.visibility >= min_visibility
    for a, b in SKELETON:
        if vis[a] and vis[b]:
            cv2.line(image, tuple(pts[a]), tuple(pts[b]), color, 2, cv2.LINE_AA)
    for p, v in zip(pts, vis, strict=True):
        if v:
            cv2.circle(image, tuple(p), 3, WHITE, -1, cv2.LINE_AA)


def draw_lines(image: np.ndarray, lines: list[str], origin: tuple[int, int] = (10, 24)) -> None:
    """Text block with a dark background for readability."""
    if not lines:
        return
    x, y = origin
    width = max(cv2.getTextSize(line, FONT, 0.55, 1)[0][0] for line in lines) + 12
    overlay = image.copy()
    cv2.rectangle(
        overlay, (x - 6, y - 18), (x + width, y + 22 * (len(lines) - 1) + 8), (0, 0, 0), -1
    )
    cv2.addWeighted(overlay, 0.55, image, 0.45, 0, image)
    for i, line in enumerate(lines):
        cv2.putText(image, line, (x, y + 22 * i), FONT, 0.55, WHITE, 1, cv2.LINE_AA)
