"""AprilTag detection on generated tags (OpenCV only, no models)."""

import cv2
import numpy as np
import pytest

from heatguard_core import BBox, TagRead
from heatguard_vision.apriltag import (
    AprilTagConfig,
    AprilTagDetector,
    head_region,
    layout_pages,
    pick_tag_for_person,
    render_printable,
    render_tag,
)


def scene_with_tag(tag_id: int, tag_px: int, at: tuple[int, int], size=(720, 1280)) -> np.ndarray:
    """White BGR frame with a tag (plus quiet zone) pasted with its top-left corner at ``at``."""
    image = np.full((*size, 3), 255, np.uint8)
    tag = cv2.cvtColor(render_tag(tag_id, size_px=tag_px), cv2.COLOR_GRAY2BGR)
    x, y = at
    image[y : y + tag.shape[0], x : x + tag.shape[1]] = tag
    return image


@pytest.mark.parametrize("family", ["tag36h11", "tag25h9", "tag16h5"])
def test_full_frame_detection_per_family(family: str) -> None:
    tag = render_tag(3, family, size_px=200)
    image = cv2.copyMakeBorder(tag, 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    reads = AprilTagDetector(AprilTagConfig(family=family)).detect(image)
    assert [r.tag_id for r in reads] == [3]
    assert reads[0].family == family


def test_corners_are_in_frame_coordinates() -> None:
    image = scene_with_tag(11, 160, at=(500, 200))
    (read,) = AprilTagDetector().detect(image)
    cx, cy = read.center
    assert cx == pytest.approx(580, abs=3) and cy == pytest.approx(280, abs=3)


def test_small_tag_on_head_is_found_by_upscaling() -> None:
    # 32 px tag on the head of a 100x300 person box
    image = scene_with_tag(7, 32, at=(134, 110))
    person = BBox(100, 100, 200, 400)
    reads = AprilTagDetector().detect_on_head(image, person)
    assert [r.tag_id for r in reads] == [7]
    cx, cy = reads[0].center
    assert cx == pytest.approx(150, abs=2) and cy == pytest.approx(126, abs=2)


def test_tag_below_head_region_is_ignored() -> None:
    image = scene_with_tag(7, 40, at=(130, 330))  # at the person's knees
    assert AprilTagDetector().detect_on_head(image, BBox(100, 100, 200, 400)) == []


def test_rotated_tag_is_detected() -> None:
    tag = cv2.copyMakeBorder(
        render_tag(5, size_px=160), 80, 80, 80, 80, cv2.BORDER_CONSTANT, value=255
    )
    h, w = tag.shape
    m = cv2.getRotationMatrix2D((w / 2, h / 2), 30, 1.0)
    rotated = cv2.warpAffine(tag, m, (w, h), borderValue=255)
    assert [r.tag_id for r in AprilTagDetector().detect(rotated)] == [5]


def test_head_region_geometry_and_clipping() -> None:
    r = head_region(BBox(100, 100, 200, 400), (720, 1280), AprilTagConfig())
    assert (r.x1, r.y1, r.x2, r.y2) == (85, 55, 215, 220)
    r = head_region(BBox(0, 0, 100, 300), (720, 1280), AprilTagConfig())
    assert (r.x1, r.y1) == (0, 0)


def test_pick_tag_closest_to_box_center() -> None:
    def tag(tag_id: int, x: float) -> TagRead:
        return TagRead(tag_id, np.array([[x, 0], [x + 10, 0], [x + 10, 10], [x, 10]], np.float32))

    box = BBox(100, 0, 200, 300)
    assert pick_tag_for_person([tag(1, 100), tag(2, 145)], box).tag_id == 2
    assert pick_tag_for_person([], box) is None


def test_printable_tag_size_and_layout() -> None:
    printable = render_printable(3, size_mm=80, dpi=300)
    assert printable.tag_px % 8 == 0
    assert printable.tag_mm == pytest.approx(80, abs=0.7)
    assert [r.tag_id for r in AprilTagDetector().detect(printable.image)] == [3]
    # 80 mm tags: one per row, two rows per A4 page; 40 mm tags: 3 x 4 per page
    pages = layout_pages([render_printable(i, size_mm=80).image for i in range(10)])
    assert len(pages) == 5
    assert pages[0].shape == (3508, 2480)
    assert len(layout_pages([render_printable(i, size_mm=40).image for i in range(12)])) == 1
    assert layout_pages([]) == []
