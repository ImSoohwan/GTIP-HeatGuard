"""Printable AprilTag images (for helmets).

Print at 100% ("actual size") so ``size_mm`` matches. ``size_mm`` is the outer edge of the black
border; a white quiet zone is added around it because tags need one to be detected.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from heatguard_vision.apriltag.detector import ARUCO_DICTIONARIES, TagFamily

MM_PER_INCH = 25.4
A4_MM = (210.0, 297.0)

CELLS_PER_SIDE: dict[str, int] = {"tag36h11": 8, "tag36h10": 8, "tag25h9": 7, "tag16h5": 6}
"""Cells across one tag side including the black border (rendering uses whole cells)."""


def mm_to_px(mm: float, dpi: int) -> int:
    return int(round(mm / MM_PER_INCH * dpi))


def render_tag(tag_id: int, family: TagFamily = "tag36h11", size_px: int = 800) -> np.ndarray:
    """Bare tag (black border to black border), grayscale uint8, ``size_px`` rounded to cells."""
    cells = CELLS_PER_SIDE[family]
    size_px = max(cells, round(size_px / cells) * cells)
    dictionary = cv2.aruco.getPredefinedDictionary(ARUCO_DICTIONARIES[family])
    return cv2.aruco.generateImageMarker(dictionary, tag_id, size_px, borderBits=1)


@dataclass(frozen=True, slots=True)
class PrintableTag:
    tag_id: int
    image: np.ndarray
    """Grayscale tag with quiet zone, label and cut line."""
    tag_px: int
    """Tag edge length in pixels (outer black border)."""
    dpi: int

    @property
    def tag_mm(self) -> float:
        return self.tag_px / self.dpi * MM_PER_INCH


def render_printable(
    tag_id: int, family: TagFamily = "tag36h11", size_mm: float = 80.0, dpi: int = 300
) -> PrintableTag:
    tag = render_tag(tag_id, family, mm_to_px(size_mm, dpi))
    px = tag.shape[0]
    margin = px // CELLS_PER_SIDE[family]  # quiet zone = one cell
    label_h = int(px * 0.18)
    canvas = np.full((px + 2 * margin + label_h, px + 2 * margin), 255, np.uint8)
    canvas[margin : margin + px, margin : margin + px] = tag
    cv2.putText(
        canvas,
        f"{family}  ID {tag_id}",
        (margin, px + 2 * margin + int(label_h * 0.6)),
        cv2.FONT_HERSHEY_SIMPLEX,
        label_h / 60,
        0,
        max(1, label_h // 25),
        cv2.LINE_AA,
    )
    cv2.rectangle(canvas, (0, 0), (canvas.shape[1] - 1, canvas.shape[0] - 1), 200, 1)  # cut line
    return PrintableTag(tag_id, canvas, px, dpi)


def layout_pages(
    images: list[np.ndarray],
    dpi: int = 300,
    page_mm: tuple[float, float] = A4_MM,
    gap_mm: float = 5.0,
) -> list[np.ndarray]:
    """Place grayscale images left-to-right, top-to-bottom on as many pages as needed."""
    page_w, page_h = mm_to_px(page_mm[0], dpi), mm_to_px(page_mm[1], dpi)
    gap = mm_to_px(gap_mm, dpi)
    pages: list[np.ndarray] = []
    page = np.full((page_h, page_w), 255, np.uint8)
    x = y = gap
    row_h = 0
    used = False
    for image in images:
        h, w = image.shape[:2]
        if w > page_w - 2 * gap or h > page_h - 2 * gap:
            raise ValueError("a tag does not fit on the page; reduce size_mm")
        if x + w > page_w - gap:
            x, y, row_h = gap, y + row_h + gap, 0
        if y + h > page_h - gap:
            pages.append(page)
            page = np.full((page_h, page_w), 255, np.uint8)
            x = y = gap
            row_h = 0
        page[y : y + h, x : x + w] = image
        used = True
        x += w + gap
        row_h = max(row_h, h)
    if used:
        pages.append(page)
    return pages
