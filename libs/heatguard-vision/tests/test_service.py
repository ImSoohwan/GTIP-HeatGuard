"""detect_workers end to end with a fake person tracker and a real tag in the image."""

import cv2
import numpy as np

from heatguard_core import BBox, FakeClock
from heatguard_vision.apriltag import render_tag
from heatguard_vision.identity import WorkerIdService
from heatguard_vision.person import PersonTrack

PERSON = BBox(100, 100, 200, 400)


class FakeTracker:
    def track(self, image: np.ndarray) -> list[PersonTrack]:
        return [PersonTrack(1, PERSON, 0.9)]


def frame_with_helmet_tag(tag_id: int) -> np.ndarray:
    image = np.full((720, 1280, 3), 255, np.uint8)
    tag = cv2.cvtColor(render_tag(tag_id, size_px=40), cv2.COLOR_GRAY2BGR)
    image[110:150, 130:170] = tag
    return image


def test_detect_workers_identifies_after_two_frames() -> None:
    clock = FakeClock()
    service = WorkerIdService(lambda camera_id: FakeTracker(), clock=clock)
    image = frame_with_helmet_tag(12)

    assert service.detect_workers(image, "cam-0") == []
    clock.advance(0.2)
    (detection,) = service.detect_workers(image, "cam-0")

    assert detection.worker_id == "W-012"
    assert detection.session_id == "W-012/1"
    assert detection.camera_id == "cam-0"
    assert detection.box == (100, 100, 200, 400)
    assert detection.observed_at == clock.utc_now()


def test_identify_reports_unidentified_persons_and_tag_reads() -> None:
    service = WorkerIdService(lambda camera_id: FakeTracker(), clock=FakeClock())
    result = service.identify(np.full((720, 1280, 3), 255, np.uint8), "cam-0", t=0.0)
    assert len(result.persons) == 1
    assert result.detections == ()
    assert result.tags == {1: ()}
