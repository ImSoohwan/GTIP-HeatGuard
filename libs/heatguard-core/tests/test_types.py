import numpy as np
import pytest

from heatguard_core import NUM_JOINTS, SKELETON, BBox, Joint, Keypoints, TagRead, TrackKey


def test_track_key_str_and_order() -> None:
    assert str(TrackKey("cam-0", 3)) == "cam-0:3"
    assert sorted([TrackKey("b", 1), TrackKey("a", 2)])[0] == TrackKey("a", 2)


def test_bbox_geometry() -> None:
    box = BBox.from_xyxy([10, 20, 50, 100])
    assert (box.width, box.height) == (40, 80)
    assert box.center == (30, 60)
    assert box.as_int_tuple() == (10, 20, 50, 100)


def test_bbox_rejects_inverted_box() -> None:
    with pytest.raises(ValueError):
        BBox(10, 10, 5, 20)


def test_bbox_clip() -> None:
    assert BBox(-5, -5, 700, 500).clip(640, 480) == BBox(0, 0, 640, 480)


def test_tag_read_center_and_shape_check() -> None:
    corners = np.array([[0, 0], [10, 0], [10, 10], [0, 10]], np.float32)
    assert TagRead(3, corners).center == (5.0, 5.0)
    with pytest.raises(ValueError):
        TagRead(3, np.zeros((3, 2)))


def test_joint_order_and_skeleton() -> None:
    assert NUM_JOINTS == 12
    assert Joint.L_HIP == 6 and Joint.R_ANKLE == 11
    assert len(SKELETON) == 12
    assert all(a in Joint and b in Joint for a, b in SKELETON)


def test_keypoints_validation_and_visibility() -> None:
    vis = np.linspace(0, 1, NUM_JOINTS, dtype=np.float32)
    kp = Keypoints(np.zeros((NUM_JOINTS, 2), np.float32), vis)
    assert kp.visible(0.5).sum() == 6
    with pytest.raises(ValueError):
        Keypoints(np.zeros((33, 2)), np.zeros(33))
