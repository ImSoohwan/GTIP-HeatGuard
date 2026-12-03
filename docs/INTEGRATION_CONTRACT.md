# Integration Contract — HeatGuard CV ↔ dashboard (`gtip-2026-wbgt`)

> Updated 2026-12-03, matches this repo at Phase 6. Based on `alaireselene/gtip-2026-wbgt` @
> `3bb921b`. Goal: the CV system produces outputs in the shapes the dashboard stack already uses,
> so merging is mostly copy + wire. §5 lists the changes requested on the dashboard side (W2-01).

## 1. How the dashboard stack connects detection to the UI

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
- The dashboard's fall worker re-implements Soohwan's `detect_fall.py`. This repo therefore keeps
  only a per-frame fall-model adapter and does not duplicate confirmation or alerting.

## 2. Existing dashboard types we match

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

# apps/api/src/wbgt_pilot/source_health.py
@dataclass class SourceHealth:
    source_id, state, updated_at, last_frame_at, reconnect_attempts,
    model_version, model_checksum, last_error

# apps/api/src/wbgt_pilot/heat.py
class Workload(StrEnum)                 # light / moderate / heavy / very_heavy
```

Conventions kept here: `@dataclass(frozen=True, slots=True)`, `StrEnum`, timezone-aware UTC
`datetime` at every boundary (monotonic seconds only inside the CV process), `Protocol` for
injectable components, ruff line length 100, Python 3.12.

## 3. What the CV system produces (implemented)

All types live in `heatguard_core` (numpy only, no torch/mediapipe), so the API can import them
without the vision stack.

```python
type WorkerId = str        # "W-002" = "W-{tag_id:03d}", stable across runs; never a name
type SessionId = str       # "W-002/1"; a new session starts after ≥ 15 min absent from all cameras
type CameraId = str        # "cam-0"; meant to equal the dashboard source_id

@dataclass(frozen=True, slots=True)
class Detection:                      # identical to wbgt_worker.model.Detection (fall adapter output)
    track_id: int | None
    class_id: int                     # fall model: 0 = fall
    confidence: float
    box: tuple[int, int, int, int]

@dataclass(frozen=True, slots=True)
class WorkerDetection:                # AprilTag identity, one per identified person per frame
    worker_id: WorkerId
    session_id: SessionId
    tag_id: int
    camera_id: CameraId
    track_id: int                     # tracker ID, unique within camera_id only
    box: tuple[int, int, int, int]
    confidence: float                 # share of recent tag votes agreeing with tag_id (0–1)
    observed_at: datetime

class WorkloadLevel(StrEnum):         # values equal wbgt_pilot.heat.Workload (minus very_heavy)
    LIGHT = "light"; MODERATE = "moderate"; HEAVY = "heavy"

@dataclass(frozen=True, slots=True)
class WorkloadObservation:            # layer (1) raw observation, best camera per worker
    worker_id: WorkerId
    camera_id: CameraId
    level: WorkloadLevel
    intensity: float                  # body heights per second, averaged over window_seconds
    window_seconds: float
    observed_at: datetime

class LayerName(StrEnum):  WORKLOAD = "workload"; WORK_TIME = "work_time";
                           SKIN_TEMP = "skin_temp"; WBGT = "wbgt"
class ScoreStatus(StrEnum): OK = "ok"; DUMMY = "dummy"; UNAVAILABLE = "unavailable"

@dataclass(frozen=True, slots=True)
class LayerScore:                     # one layer, one worker, one moment
    worker_id: WorkerId
    layer: LayerName
    score: float | None               # 0–100; None exactly when status is UNAVAILABLE
    status: ScoreStatus
    policy_id: str                    # e.g. "workload.level_table@provisional(light=30,moderate=60,heavy=90)"
    observed_at: datetime
    reason: str | None = None         # why UNAVAILABLE, e.g. "no WBGT source"

@dataclass(frozen=True, slots=True)
class RiskIndex:                      # fused pre-detection heat-risk index
    worker_id: WorkerId
    score: float | None               # 0–100 = Σ wᵢ·scoreᵢ; None when UNAVAILABLE
    status: ScoreStatus               # DUMMY if any input was DUMMY
    policy_id: str                    # e.g. "fusion.weighted_sum_strict@provisional(workload=0.25,...)"
    observed_at: datetime
    missing_layers: tuple[LayerName, ...] = ()

@dataclass(frozen=True, slots=True)
class SourceHealth:                   # field-compatible with wbgt_pilot SourceHealth
    source_id: str                    # e.g. "wbgt:dummy", "skin_temp:dummy", or a real sensor id
    state: Literal["connecting", "live", "stale", "stopped"]
    updated_at: datetime
    last_frame_at: datetime | None
    reconnect_attempts: int
    model_version: str
    model_checksum: str
    last_error: str | None = None
    simulated: bool = False           # NEW, last with a default: True for dummy sources
```

Rules every value follows:

- **Never simulated for real sensors.** A layer without a working source is `UNAVAILABLE`
  (`score=None`, `reason` set). Dummy data appears only when the config says
  `source = "dummy"`, and then `status = DUMMY` and `SourceHealth.simulated = True`.
- **Strict fusion (current team decision):** any weighted layer `UNAVAILABLE` → `RiskIndex`
  `UNAVAILABLE` with `missing_layers`; any `DUMMY` input → `RiskIndex.status = DUMMY`.
- **Provisional scoring is visible:** `policy_id` names the rule and its parameters, so the
  dashboard can show or filter provisional numbers, and changing a rule never changes the schema.
  Current rules: workload light/moderate/heavy = 30/60/90; work time 0–2 h → 0–100 linear;
  skin temp and WBGT use dummy ramps; fusion weights 0.25 each.
- Unidentified people are never emitted: everything per worker needs a bound tag.

Where it comes from in code: `WorkerIdService.detect_workers(frame, camera_id)`
(`heatguard_vision.identity`), and `SystemPipeline.snapshot()` (`heatguard_pipeline`), which
returns a `SceneState` with one `WorkerState` per worker (session, cameras, level, work time per
level, all `LayerScore`s and the `RiskIndex`).

## 4. Proposed mapping into the dashboard store (Phase 8, `apps/worker`)

A HeatGuard worker process, following the `FallWorker` pattern, would write into the shared
`data_dir` at a fixed rate (e.g. 1 Hz):

| CV output | Dashboard target | Note |
|---|---|---|
| `LayerScore` ×4 + `RiskIndex` per worker | new store, e.g. `WorkerRiskStore` (latest row per worker + history) | needs §5 item 2 |
| `SourceHealth` per camera and sensor source | existing `SourceHealthStore` | `simulated` is a new optional field |
| `RiskIndex` crossing a threshold | `Event(event_type=HEAT, …, worker_id=…)` | threshold rule to be agreed (§6) |
| `WorkerDetection` overlapping a confirmed fall | `Event(event_type=FALL).worker_id` | needs §5 item 1 |

## 5. Requested dashboard-side changes (W2-01)

1. **`Event.worker_id: str | None`** (and in the API/SSE payloads). Set when a fall or heat event
   can be tied to an AprilTag worker; `None` otherwise. `track_ref` stays as is.
2. **Per-worker pre-detection state**: a store plus an endpoint, e.g. `GET /workers` → per worker
   `worker_id`, `session_id`, last seen, `level`, work time per level, the four `LayerScore`s
   (`score`, `status`, `policy_id`, `reason`) and the `RiskIndex` (`score`, `status`,
   `missing_layers`); SSE update on change.
3. **Display rules**: `status = unavailable` → "N/A" (never 0); `status = dummy` → visibly marked
   (e.g. `47*` or a "DUMMY" badge), never mixed silently with real values.
4. **`SourceHealth.simulated: bool = False`** (optional field, appended last; old rows stay valid),
   plus source entries for the HeatGuard worker, the thermal camera and the WBGT station.
5. **WBGT input**: the HeatGuard WBGT layer needs the station reading. Proposal: the API keeps the
   latest `/sensors/env-telemetry` WBGT in `data_dir`, and a `WbgtSource` implementation in this
   repo reads it (no simulated fallback; stale → UNAVAILABLE).

## 6. Decided vs. open

Decided (this repo):
- `worker_id = "W-{tag_id:03d}"`, optional overrides in `[[identity.workers]]` of the config
  (no names or personal data anywhere); long absence starts a new **session**, not a new worker.
- One process with one thread per camera and a shared identity, so the same worker is recognized
  across cameras and work time is counted once. (The dashboard runs one worker process per camera;
  to be reconciled when merging into `apps/worker`.)
- Fusion runs in the CV process; the dashboard stores and displays the result.
- Weights and scoring rules live in config (`[scoring.*]`, `[fusion]`), not in code.

Open (team):
- Evidence-based scoring rules to replace the provisional ones, and the fusion weights.
- Whether one `UNAVAILABLE` layer should keep blocking the index, or the index should be
  computed from the available layers with a flag.
- Override rule (e.g. any single layer ≥ 90 sets a floor) and the HEAT-event threshold.
- Which fall weights are canonical (`fall_detection_best.pt` on the dashboard,
  `mixed_100_epoch_09072026.pt` as the legacy default here) and how they are distributed.
- Python 3.12 + `mediapipe==0.10.14` + `protobuf==4.25.3`: verified on Windows; to be confirmed
  on the dashboard machine.
