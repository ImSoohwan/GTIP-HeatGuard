import argparse
from dataclasses import dataclass
from hashlib import file_digest
from pathlib import Path

from wbgt_pilot.source_health import SourceHealthStore, utc_now
from wbgt_pilot.workload import WorkloadStore
from wbgt_worker.capture import LatestFrameCapture
from wbgt_worker.work_intensity import ANALYSIS_RATE, MODEL_VERSION, WorkIntensityModel


@dataclass(frozen=True)
class WorkloadModelIdentity:
    version: str
    checksum: str


def main() -> None:
    parser = argparse.ArgumentParser(description="Estimate workload from one RGB video source")
    parser.add_argument("--stream-url", required=True)
    parser.add_argument("--detector-model", type=Path, required=True)
    parser.add_argument("--pose-model", type=Path, required=True)
    parser.add_argument("--data-dir", type=Path, default=Path("./var"))
    parser.add_argument("--camera", default="camera-01")
    parser.add_argument("--replay", action="store_true", help="Stop at video-file EOF")
    args = parser.parse_args()

    checksums = []
    for path in (args.detector_model, args.pose_model):
        with path.open("rb") as model_file:
            checksums.append(file_digest(model_file, "sha256").hexdigest())
    identity = WorkloadModelIdentity(MODEL_VERSION, ":".join(checksums))
    health_store = SourceHealthStore(args.data_dir / "work-intensity")
    store = WorkloadStore(args.data_dir)
    capture = LatestFrameCapture(
        source=args.stream_url,
        source_id=args.camera,
        health_store=health_store,
        model_identity=identity,
        replay=args.replay,
    )
    model = WorkIntensityModel(args.detector_model, args.pose_model)
    sequence = 0
    last_analysis = None
    capture.start()
    try:
        while True:
            frame = capture.next_frame(sequence, timeout=1.0)
            if frame is None:
                health = health_store.read()
                if health is not None and health.state == "stopped":
                    if health.last_error or not sequence:
                        raise RuntimeError(health.last_error or "source produced no frames")
                    return
                continue
            sequence = frame.sequence
            time = frame.observed_at.timestamp()
            if last_analysis is not None and time - last_analysis < 0.95 / ANALYSIS_RATE:
                continue
            last_analysis = time
            score = model.score(frame.image, time)
            # Replay uses media timing for motion and processing time for output freshness.
            observed_at = utc_now() if args.replay else frame.observed_at
            store.publish(args.camera, observed_at, identity.version, score)
    finally:
        capture.stop()
        model.close()
        if not args.replay:
            store.publish(args.camera, utc_now(), identity.version, None)


if __name__ == "__main__":
    main()
