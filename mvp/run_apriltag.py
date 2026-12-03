"""Standalone AprilTag worker-ID demo: person tracking + helmet tags -> stable worker IDs.

    uv run python mvp/run_apriltag.py                         # webcam 0
    uv run python mvp/run_apriltag.py --source clip.mp4 --every-frame --no-window --record out.mp4

Keys: q / Esc quit.

Drawing here is deliberately minimal; the unified overlay (heatguard-viz) replaces it later.
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import RatePacer, add_source_args, camera_config, runtime_paths  # noqa: E402

from heatguard_core import SystemClock  # noqa: E402
from heatguard_vision.apriltag import AprilTagConfig, AprilTagDetector  # noqa: E402
from heatguard_vision.camera import open_source  # noqa: E402
from heatguard_vision.identity import (  # noqa: E402
    FrameIdentification,
    IdentityResolver,
    WorkerIdService,
)
from heatguard_vision.models import resolve_model  # noqa: E402
from heatguard_vision.person import PersonTrackerConfig, YoloPersonTracker  # noqa: E402

GREEN = (60, 200, 60)
GRAY = (160, 160, 160)
ORANGE = (0, 160, 255)


def draw(image: np.ndarray, ident: FrameIdentification, resolver: IdentityResolver) -> None:
    by_track = {d.track_id: d for d in ident.detections}
    for person in ident.persons:
        x1, y1, x2, y2 = person.box.as_int_tuple()
        worker = by_track.get(person.track_id)
        color = GREEN if worker else GRAY
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        label = (
            f"{worker.worker_id} ({worker.confidence:.0%})"
            if worker
            else f"track {person.track_id}: ?"
        )
        cv2.putText(image, label, (x1, max(18, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        for tag in ident.tags.get(person.track_id, ()):
            cv2.polylines(image, [tag.corners.astype(np.int32)], True, ORANGE, 2)
            cx, cy = (int(v) for v in tag.center)
            cv2.putText(
                image, str(tag.tag_id), (cx + 6, cy), cv2.FONT_HERSHEY_SIMPLEX, 0.6, ORANGE, 2
            )
    y = 24
    for p in resolver.presence(ident.t):
        state = "here" if p.visible else f"away {p.absent_s:.0f}s"
        text = f"{p.worker_id}  {p.session_id}  {state}"
        cv2.putText(image, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        y += 24


def main() -> int:
    parser = argparse.ArgumentParser(description="AprilTag worker-ID demo.")
    add_source_args(parser)
    parser.add_argument("--family", default="tag36h11", help="tag family (default: tag36h11)")
    parser.add_argument("--person-model", default=PersonTrackerConfig().model)
    args = parser.parse_args()

    paths = runtime_paths()
    clock = SystemClock()
    tracker_config = PersonTrackerConfig(model=args.person_model)
    model_path = resolve_model(tracker_config.model, paths.models_dir)
    service = WorkerIdService(
        tracker_factory=lambda _cam: YoloPersonTracker(model_path, tracker_config),
        tag_detector_factory=lambda: AprilTagDetector(AprilTagConfig(family=args.family)),
        clock=clock,
    )
    source = open_source(camera_config(args), clock)
    pacer = RatePacer(args.rate)
    writer: cv2.VideoWriter | None = None
    frames = identified = 0
    last_t = 0.0
    started = time.monotonic()
    try:
        while not source.ended:
            frame = source.next_frame()
            if frame is None or not pacer.accept(frame.t):
                continue
            ident = service.identify(frame.image, args.camera_id, frame.t)
            last_t = frame.t
            frames += 1
            identified += len(ident.detections)
            image = frame.image.copy()
            draw(image, ident, service.resolver)
            if args.record:
                if writer is None:
                    args.record.parent.mkdir(parents=True, exist_ok=True)
                    h, w = image.shape[:2]
                    fourcc = cv2.VideoWriter.fourcc(*"mp4v")
                    writer = cv2.VideoWriter(str(args.record), fourcc, args.rate, (w, h))
                writer.write(image)
            if not args.no_window:
                cv2.imshow("HeatGuard - AprilTag worker ID", image)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        source.release()
        if writer is not None:
            writer.release()
        cv2.destroyAllWindows()

    elapsed = time.monotonic() - started
    print(f"analyzed {frames} frames in {elapsed:.1f}s; {identified} worker detections")
    for p in service.resolver.presence(last_t):
        print(f"  {p.worker_id}  session {p.session_id}  cameras {list(p.camera_ids)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
