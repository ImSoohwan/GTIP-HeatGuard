"""Guards for the pinned CV stack (see docs/MIGRATION_PLAN.md, section 7)."""

import importlib.metadata as md

import pytest


def test_only_one_opencv_distribution_is_installed() -> None:
    assert md.version("opencv-contrib-python")
    for other in ("opencv-python", "opencv-python-headless", "opencv-contrib-python-headless"):
        with pytest.raises(md.PackageNotFoundError):
            md.version(other)


def test_apriltag_round_trip_with_opencv_aruco() -> None:
    import cv2

    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    marker = cv2.aruco.generateImageMarker(dictionary, 5, 200, borderBits=1)
    image = cv2.copyMakeBorder(marker, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_APRILTAG
    _, ids, _ = cv2.aruco.ArucoDetector(dictionary, params).detectMarkers(image)
    assert ids is not None and ids.flatten().tolist() == [5]


def test_mediapipe_tasks_pose_landmarker_is_available() -> None:
    import mediapipe as mp

    assert md.version("mediapipe") == "0.10.18"
    assert hasattr(mp.tasks.vision, "PoseLandmarker")


def test_numpy_is_below_2() -> None:
    import numpy as np

    assert int(np.__version__.split(".")[0]) < 2
