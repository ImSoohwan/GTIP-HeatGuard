"""Standalone work-time demo: worker IDs (AprilTag) + work intensity + accumulated work time.

    uv run python mvp/run_work_time.py                      # webcam 0
    uv run python mvp/run_work_time.py --source clip.mp4 --every-frame --no-window --record out.mp4

Shows, per worker: session, current level, work time per level, and the scores of layers (1)
workload and (2) work_time with their provisional policies. Keys: q / Esc quit.

Time of a person who is not identified yet is kept as pending and credited once the helmet tag
has been read (see heatguard_risk.layers.work_time.ledger).
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _common import DemoOutput, RatePacer, add_source_args, camera_config, runtime_paths  # noqa: E402
from _draw import LEVEL_COLORS, draw_lines, draw_person, fmt_hms, level_text  # noqa: E402

from heatguard_core import LayerScore, SystemClock, WorkerId, WorkloadLevel  # noqa: E402
from heatguard_risk.layers.work_time import WorkTimeLayer  # noqa: E402
from heatguard_risk.layers.workload import PersonPose, WorkloadLayer  # noqa: E402
from heatguard_vision.apriltag import AprilTagConfig, AprilTagDetector  # noqa: E402
from heatguard_vision.camera import open_source  # noqa: E402
from heatguard_vision.identity import WorkerIdService  # noqa: E402
from heatguard_vision.models import resolve_model  # noqa: E402
from heatguard_vision.person import PersonTrackerConfig, YoloPersonTracker  # noqa: E402
from heatguard_vision.pose import MediaPipePoseEstimator, PoseConfig  # noqa: E402

TITLE = "HeatGuard - work time"


def fmt_score(s: LayerScore) -> str:
    return "N/A" if s.score is None else f"{s.score:.0f}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Work-time demo.")
    add_source_args(parser)
    parser.add_argument("--family", default="tag36h11", help="tag family (default: tag36h11)")
    args = parser.parse_args()

    paths = runtime_paths()
    clock = SystemClock()
    tracker_config = PersonTrackerConfig()
    person_model = resolve_model(tracker_config.model, paths.models_dir)
    service = WorkerIdService(
        tracker_factory=lambda _cam: YoloPersonTracker(person_model, tracker_config),
        tag_detector_factory=lambda: AprilTagDetector(AprilTagConfig(family=args.family)),
        clock=clock,
    )
    pose = MediaPipePoseEstimator(resolve_model(PoseConfig().model, paths.models_dir))
    workload = WorkloadLayer(clock=clock)
    work_time = WorkTimeLayer(levels=workload, clock=clock)

    source = open_source(camera_config(args), clock)
    pacer = RatePacer(args.rate)
    output = DemoOutput(TITLE, args)
    cam = args.camera_id
    frames = 0
    last_t = 0.0
    started = time.monotonic()
    try:
        while not source.ended:
            frame = source.next_frame()
            if frame is None or not pacer.accept(frame.t):
                continue
            t = last_t = frame.t
            ident = service.identify(frame.image, cam, t)
            poses = [
                PersonPose(p.track_id, p.box, pose.estimate(frame.image, p.box))
                for p in ident.persons
            ]
            assignments = ident.update.assignments
            samples = workload.update(cam, t, poses, assignments)
            work_time.ingest(cam, t, ident.update.events, assignments, samples)
            frames += 1

            image = frame.image.copy()
            for s in samples:
                a = assignments.get(s.track)
                who = a.worker_id if a else f"{s.track.camera_id}:{s.track.track_id} ?"
                draw_person(
                    image, s.box, f"{who} {level_text(s.level)}", LEVEL_COLORS[s.level], s.keypoints
                )
                for tag in ident.tags.get(s.track.track_id, ()):
                    x, y = (int(v) for v in tag.center)
                    draw_lines(image, [f"tag {tag.tag_id}"], (x + 8, y))
            lines = [
                f"{cam}  {pacer.effective_hz:.1f}/{args.rate:g} Hz",
                "session    level     work (L-M-H s)       scores W  T",
            ]
            for p in service.resolver.presence(t):
                lines.append(_worker_line(p.worker_id, p.visible, t, workload, work_time))
            draw_lines(image, lines)
            if not output.show(image):
                break
    except KeyboardInterrupt:
        pass
    finally:
        source.release()
        pose.close()
        output.close()

    print(f"analyzed {frames} frames in {time.monotonic() - started:.1f}s")
    for session in work_time.ledger.sessions():
        per_level = "  ".join(f"{lv.value} {session.seconds[lv]:.1f}s" for lv in WorkloadLevel)
        print(f"  {session.session_id}: total {session.total_seconds:.1f}s  ({per_level})")
    for worker_id in work_time.ledger.workers():
        w, tm = workload.score(worker_id, last_t), work_time.score(worker_id, last_t)
        print(f"  {worker_id}: workload {fmt_score(w)} ({w.status}), work_time {fmt_score(tm)}")
    return 0


def _worker_line(
    worker_id: WorkerId, visible: bool, t: float, workload: WorkloadLayer, work_time: WorkTimeLayer
) -> str:
    session = work_time.session(worker_id)
    level = workload.representative_level(worker_id, t)
    times = (
        "-"
        if session is None
        else (
            f"{fmt_hms(session.total_seconds)} "
            + "-".join(f"{session.seconds[lv]:.0f}" for lv in WorkloadLevel)
        )
    )
    sid = "-" if session is None else session.session_id
    state = level_text(level) if visible else "away"
    w, tm = workload.score(worker_id, t), work_time.score(worker_id, t)
    return f"{sid:<10} {state:<9} {times:<20} W {fmt_score(w):>3}  T {fmt_score(tm):>3}"


if __name__ == "__main__":
    raise SystemExit(main())
