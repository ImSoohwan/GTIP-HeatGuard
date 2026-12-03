# Integration Contract — HeatGuard CV ↔ Shaun's dashboard

> 2026-12-03 draft. Based on `alaireselene/gtip-2026-wbgt` @ `3bb921b`.
> Goal: the new CV system produces outputs in the same shape Shaun's stack already consumes, so merging is mostly copy + wire.

## 1. How Shaun's stack connects detection to the dashboard
```
Camera ──RTSP──▶ MediaMTX ──▶ worker process (apps/worker, FallWorker.run)
                                 ├─ model.detect(frame) -> list[Detection]     (Protocol, injectable)
                                 ├─ TrackFallConfirmation (evidence over time)
                                 ├─ EventStore.create(Event, idempotency_key)  → SQLite in data_dir
                                 ├─ SourceHealthStore.write(SourceHealth)      → data_dir
                                 └─ EvidenceBuffer snapshot                    → data_dir
FastAPI (apps/api) reads data_dir ──▶ REST /events /monitoring /heat /devices
                                  ──▶ SSE  /event-stream  ──▶ React dashboard (apps/web)
ESP32 ──HTTP POST /sensors/env-telemetry──▶ FastAPI
```
- Workers do **not** call the API over HTTP; they write to the shared store.
- Shaun's fall worker is a reimplementation of Soohwan's `detect_fall.py` + `fall_detection_best.pt`.

## 2. Existing types to match
```python
# apps/worker/wbgt_worker/model.py
@dataclass(frozen=True, slots=True)
class Detection:
    track_id: int | None
    class_id: int
    confidence: float
    box: tuple[int, int, int, int]   # x1, y1, x2, y2 (pixels)

# apps/api/src/wbgt_pilot/events.py
class EventType(StrEnum): FALL, HEAT
class EventState(StrEnum): CANDIDATE → MODEL_CONFIRMED → ACTIVE → ACKNOWLEDGED → RESOLVED
@dataclass(frozen=True, slots=True)
class Event:
    event_id, event_type, source_id, observed_at, state,
    acknowledged_by, acknowledged_at, snapshot_path,
    model_version, model_checksum, confirmation_latency_seconds,
    track_ref   # non-identifying region hash, NOT a worker ID

# apps/api/src/wbgt_pilot/heat.py
class Workload(StrEnum)                 # exists already (used as config, not per-worker)
@dataclass class ThermalVisibleObservation:
    observed_at, thermal_source_id, visible_source_id, relative_signal: float
```
New code should use the same conventions: `@dataclass(frozen=True, slots=True)`, `StrEnum`, timezone-aware UTC `datetime`, `Protocol` for injectable components, ruff line length 100.

## 3. Outputs the new CV system will produce (proposal)
```python
@dataclass(frozen=True, slots=True)
class WorkerDetection:            # AprilTag
    worker_id: str                # stable, from tag ID mapping (e.g. "W-002")
    tag_id: int
    camera_id: str                # matches Shaun's source_id / camera path
    box: tuple[int, int, int, int]
    confidence: float             # decision margin / quality
    observed_at: datetime

class WorkloadLevel(StrEnum): LIGHT, MODERATE, HEAVY   # align with heat.Workload values

@dataclass(frozen=True, slots=True)
class WorkloadObservation:        # MediaPipe
    worker_id: str
    camera_id: str
    level: WorkloadLevel
    score: float                  # 0–100 layer score
    window_seconds: float
    observed_at: datetime

@dataclass(frozen=True, slots=True)
class LayerScore:                 # generic for all 4 pre-detection layers
    worker_id: str
    layer: str                    # "workload" | "work_time" | "skin_temp_dev" | "wbgt"
    score: float | None           # 0–100, None = UNAVAILABLE (never simulated)
    observed_at: datetime
```

## 4. Changes to request from Shaun (W2-01, his side)
1. `Event.worker_id: str | None` — set when an AprilTag ID is associated (fall alerts show who fell)
2. Storage + endpoint for per-worker pre-detection state, e.g. `GET /workers` → latest `LayerScore`s + fused heat-risk index (0–100) per worker
3. `SourceHealth` entries for new sources (apriltag/workload worker, thermal edge) so outages show as UNAVAILABLE
4. Decide: is the fused index computed in a worker (written to store) or in the API on read?
5. Fusion weights + override rule (e.g. any layer ≥ 90 sets a floor) live in config, not code

## 5. Open questions
- Tag ID → worker_id mapping: config file (yaml) owned by whom?
- Multi-camera: one worker process per camera (Shaun's pattern) or one process for all?
- Python 3.12: confirm `mediapipe==0.10.14` + `protobuf==4.25.3` install on 3.12 (Windows + Shaun's macOS/Linux)
