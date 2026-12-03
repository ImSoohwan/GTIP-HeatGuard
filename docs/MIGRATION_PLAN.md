# Migration Plan: legacy code → HeatGuard repo (W1-04)

> Written 2026-12-03, before any code. Based on a full read of the legacy feature folders
> (`work_intensity/`, `fall_detection/`), kept locally as read-only reference (not in git).
>
> **Hard rule:** the new system never imports, references, or reads paths from the legacy folders.
> Needed logic is re-written (ported) into the new packages.

---

## 0. Summary

- The 4 pre-detection layers live side by side in
  `libs/heatguard-risk/src/heatguard_risk/layers/{workload,work_time,skin_temp,wbgt}/`.
- Shared infrastructure (camera, person tracking, pose, AprilTag, worker identity) is implemented
  **once** in `heatguard-vision` and reused by every layer.
- `work_time` consumes the `WorkloadSample`s emitted by `workload`, keeping the legacy rule
  "work time = time with a classified intensity level".
- `wbgt` and `skin_temp` are **dummy sources + dummy scores** for now, implementing the same
  `Protocol` as the future real sensors, so only the source needs swapping later.
- Layer scores come from pluggable **scoring policies**. The current ones are provisional and
  labelled as such; evidence-based policies replace them by adding a class + changing config.
- Fusion: weighted sum with provisional equal weights. **If any layer is UNAVAILABLE, the final
  risk index is UNAVAILABLE** (to be revisited with the team).
- All visual output is one composited video (all cameras + all layer info), with every overlay
  toggled through `OverlayOptions` (config, CLI flags, hotkeys at runtime).
- The PySide6 GUI is not ported: settings → TOML, tuning → OpenCV-trackbar MVP script.
- All code comments and all repo docs are written in **English**.

---

## 1. Legacy inventory and disposition

### 1-1. `work_intensity/` (Python 3.10.11 — main source)

| File | What it does | Disposition |
|---|---|---|
| `core/config.py` | Constants: model paths, resolution, thresholds, tag params, colors | **Split**: per-module `*Config` dataclass defaults + `config/heatguard.example.toml`. No paths relative to the app folder |
| `core/camera.py` | Webcam probing, latest-frame reader thread | **Port** → `heatguard_vision/camera/`. Add RTSP (MediaMTX) URLs. Files run either "real-time" or "every frame, deterministic" (for eval/tests) |
| `core/detector.py` | YOLO11n + ByteTrack person tracking | **Port** → `heatguard_vision/person/` (`PersonTracker` Protocol + ultralytics impl) |
| `core/pose.py` | MediaPipe PoseLandmarker (IMAGE mode, padded crop), 12 joints, skeleton | **Port** → `heatguard_vision/pose/`. Joint/skeleton constants go to core |
| `core/tags.py` | AprilTag 36h11 via OpenCV aruco, head-crop detection | **Port** → `heatguard_vision/apriltag/` (full-frame + head-crop). pupil-apriltags stays unused (crashed with multiple camera threads) |
| `core/identity.py` | `WorkforceHub`: tag voting, relink, absence gap, multi-camera pick, **and** time accounting | **Split**: identity → `heatguard_vision/identity/`, time accounting → `layers/work_time/`, representative level → `layers/workload/` (§3-2) |
| `core/intensity.py` | `MotionState` (EMA, body vs. limb motion, deadband, 2 s mean), `level_of` | **Port** → `layers/workload/` (numpy only) |
| `core/timekeeper.py` | `IntervalSet`, `LevelTimes`, time formatting | **Port** → `layers/work_time/` (`fmt_hms` → viz text utils) |
| `core/render.py` | Boxes, skeleton, tag outlines, labels, Pillow multilingual text | **Redesign** → individual overlays in `heatguard-viz` |
| `core/output.py` | `VideoSink` (duplicates frames to keep real-time length), worker CSV | **Port** → `heatguard_viz/recorder.py`; CSV → pipeline sink (same columns) |
| `core/pipeline.py` | Per-camera analysis threads (`CameraWorker`, `TuningWorker`) | **Redesign** → `heatguard-pipeline` (`CameraLoop`, `SystemPipeline`) |
| `core/i18n.py` | en/ko/vi strings (mostly Qt UI) | **Reduce** → only video-label strings in `heatguard_viz/i18n.py` |
| `core/settings_store.py` | settings.json validation, atomic save | **Replace** → TOML loader + dataclass validation |
| `app.py` (757 lines) | PySide6 settings/tuning/run windows, multi-camera mosaic, live log | **Not ported.** Mosaic → `heatguard_viz/mosaic.py`; live log → in-video side panel; tuning → `mvp/run_workload.py --tune` |
| `make_tags.py` | Printable AprilTag PNG / A4 sheets | **Port** → `heatguard_vision/apriltag/generate.py` + `mvp/make_tags.py` |
| `settings.json` | Last-used settings (thresholds 0.08/0.20, body weight 0.2, 6 Hz, gap 24 min) | Values become example-config defaults |
| `requirements.txt` | mediapipe 1.2.2, opencv + opencv-contrib 5.0.0.93 (both), torch 2.14.1, numpy 2.2.6, PySide6 | **Not used** → root `pyproject.toml` (§6) |
| `yolo11n.pt`, `pose_landmarker_lite.task` | Models | Not in git → `scripts/fetch_models.py` downloads from official URLs; path via `.env`/config |
| `demo_video/**` | Presentation-video production scripts | **Not ported** (not system code) |
| `output/**`, `.venv/` | Past results, virtualenv | Not ported |

### 1-2. `fall_detection/` (Python 3.10.11)

| File | What it does | Disposition |
|---|---|---|
| `detect_fall.py` | `FallDetector` (YOLOv8, 2 classes, tkinter popup, image/webcam/file modes, drawing) | **Minimal adapter only** → `heatguard_vision/fall/` (`FallModel` Protocol + ultralytics impl, same shape as Shaun's `Detection`). Confirmation logic and alerting are **not** re-implemented (Shaun's worker owns them). Used for the `fall` overlay. Default weights = legacy default `mixed_100_epoch_09072026.pt`, conf 0.75; off unless `[analysis] fall_detection` / `--fall` |
| `fall_monitor.py` | Periodic check + Discord alert thread | Not ported (Shaun's EventStore / push replaces it) |
| `discord_notification.py` | Discord webhook | **Must not be ported** — contains hard-coded webhook URLs (secrets). See §9 |
| `webcam_stream.py` | `cv2.VideoCapture` wrapper | Absorbed into `heatguard_vision/camera/` |
| `train_fall_detection.py` | YOLOv8 training | → `scripts/train_fall.py` (data path as argument). Dataset stays outside the repo; README keeps the Roboflow attributions (all 3 datasets, CC BY 4.0) |
| `dataset/`, `weights/`, `samples/`, outputs, backups, venv | Data, weights, results | Not ported |

---

## 2. Target layout

```
HeatGuard/
├─ pyproject.toml                  # uv workspace root, Python 3.12, ruff (100, E/F/I/UP), pytest
├─ .env.example                    # HEATGUARD_MODELS_DIR, HEATGUARD_CONFIG, ...
├─ config/
│  └─ heatguard.example.toml       # cameras, thresholds, worker registry, scoring policies,
│                                  # fusion weights, dummy sources, overlay defaults
├─ libs/
│  ├─ heatguard-core/              # deps: numpy only (no torch / mediapipe / cv2)
│  │  └─ src/heatguard_core/
│  │     ├─ types.py               # WorkerId, CameraId, TrackKey, BBox, Keypoints, TagRead
│  │     ├─ layers.py              # LayerName (StrEnum), LayerScore, ScoreStatus
│  │     ├─ workload.py            # WorkloadLevel (StrEnum: LIGHT / MODERATE / HEAVY)
│  │     ├─ health.py              # SourceHealth (Shaun's fields + `simulated`)
│  │     ├─ identity.py            # WorkerDetection (dashboard contract), WorkerAssignment,
│  │     │                         # identity events (consumed by work_time; risk never imports vision)
│  │     ├─ detections.py          # Detection (same shape as Shaun's)
│  │     ├─ pose.py                # Joint order, SKELETON, Keypoints
│  │     ├─ env.py                 # RuntimePaths from env vars / .env
│  │     ├─ scene.py               # SceneState / CameraState / WorkerState: one tick (viz input)
│  │     ├─ clock.py               # Clock Protocol (monotonic + UTC), FakeClock
│  │     └─ config.py              # TOML loading + validation
│  │
│  ├─ heatguard-vision/            # shared sensing infrastructure: cv2, mediapipe, ultralytics
│  │  └─ src/heatguard_vision/
│  │     ├─ camera/                # FrameSource (webcam / file / RTSP), list_cameras, RatePacer
│  │     ├─ person/                # PersonTracker Protocol + YoloByteTrackTracker
│  │     │                         # (inference_size: frames are never upscaled for YOLO)
│  │     ├─ pose/                  # PoseEstimator Protocol + MediaPipePoseEstimator
│  │     ├─ apriltag/              # AprilTagDetector (full frame / head crop), generate.py
│  │     ├─ identity/              # WorkerRegistry, IdentityResolver, detect_workers()
│  │     └─ fall/                  # FallModel Protocol + YoloFallModel (overlay only)
│  │
│  ├─ heatguard-risk/              # layers + fusion, numpy only (does not import vision)
│  │  └─ src/heatguard_risk/
│  │     ├─ layers/
│  │     │  ├─ base.py             # Layer Protocol
│  │     │  ├─ workload/           # (1) work intensity: motion.py, classify.py, scoring.py, layer.py
│  │     │  ├─ work_time/          # (2) total work time: intervals.py, ledger.py, scoring.py, layer.py
│  │     │  ├─ skin_temp/          # (3) skin-temp deviation: source.py (Protocol + Dummy), scoring.py, layer.py
│  │     │  └─ wbgt/               # (4) WBGT: source.py (Protocol + Dummy), scoring.py, layer.py
│  │     ├─ scoring.py             # ScoringPolicy Protocol, PolicySpec, policy_id helper
│  │     ├─ policies.py            # registry: config name → policy class, build_policy()
│  │     ├─ dummy.py               # DummySignal: deterministic sine + seeded noise (dummy sources)
│  │     ├─ sources.py             # SourceKind ("none" | "dummy"), SourceStatus → SourceHealth
│  │     └─ fusion.py              # FusionPolicy Protocol + WeightedSumStrict, assess(worker)
│  │
│  ├─ heatguard-viz/               # draws onto ndarrays only; no imshow / windows
│  │  └─ src/heatguard_viz/
│  │     ├─ options.py             # OverlayOptions
│  │     ├─ compositor.py          # Compositor(options, Layout).render(frames, SceneState)
│  │     ├─ mosaic.py              # multi-camera grid
│  │     ├─ overlays/              # camera.py (person_box, skeleton, apriltag, labels, fall, hud)
│  │     │                         # panel.py (header with site WBGT, worker table)
│  │     ├─ style.py               # colors, risk gradient, score text ("47", "47*" dummy, "N/A")
│  │     ├─ text.py, i18n.py       # Pillow multilingual text (en / ko / vi)
│  │     └─ recorder.py            # VideoSink
│  │
│  └─ heatguard-pipeline/          # wiring only, no UI
│     └─ src/heatguard_pipeline/
│        ├─ config.py              # SystemConfig: the whole TOML file (config/heatguard.example.toml)
│        ├─ camera_loop.py         # one camera: track → tags → pose → identity / workload
│        ├─ system.py              # SystemPipeline: N cameras + shared identity / layers / fusion
│        ├─ builder.py             # config → objects (which layers / sources / policies)
│        └─ sinks.py               # write_sessions_csv (legacy CSV columns + session_id)
│
├─ mvp/                            # standalone demos; cv2.imshow allowed only here
│  ├─ _common.py  _draw.py         # DemoOutput (window + recording), simple per-demo drawing
│  ├─ run_apriltag.py  run_workload.py (--tune: threshold / body-weight sliders, 10 s averages)
│  ├─ run_work_time.py
│  ├─ run_skin_temp_dummy.py  run_wbgt_dummy.py   # console tables on a simulated clock
│  ├─ run_fall.py
│  ├─ run_system.py                # everything: 4 layers + fusion + one composited video
│  └─ make_tags.py
├─ apps/worker/                    # later (after Shaun's W2-01): headless, writes to EventStore
├─ scripts/  fetch_models.py  train_fall.py
├─ libs/*/tests/
└─ docs/
```

### Dependency direction (one way)

```
heatguard-core  ←  heatguard-vision
       ↑        ←  heatguard-risk
       ↑        ←  heatguard-viz        (sees core types only)
       └─────── ←  heatguard-pipeline   (assembles vision + risk + viz)
                         ↑
                 mvp/   apps/worker/
```

Deviation from the original target in CLAUDE.md: work-intensity **scoring** lives in
`heatguard-risk/layers/workload`, not `heatguard-vision/workload`. Pose estimation (mediapipe)
stays in vision; keypoints → intensity → score is layer logic. This keeps the 4 layers visibly
side by side, keeps layer tests free of mediapipe/torch, and lets pose be reused by the fall
"lying down vs. collapsed" idea. Two packages are added: `heatguard-viz`, `heatguard-pipeline`.

---

## 3. Worker identity (new rules)

The legacy rule numbered workers in order of first sighting (`worker_001`, …) and created a
**new worker** when the same tag reappeared after a long absence. That makes IDs unstable across
runs and cameras restarts, which the dashboard cannot use. New rules:

### 3-1. Stable `worker_id`
- `worker_id` is derived from the tag and is stable across runs: **`W-{tag_id:03d}`**
  (tag 2 → `W-002`), matching the contract example.
- An optional registry in config overrides or restricts this:
  ```toml
  [identity]
  tag_family = "tag36h11"
  unknown_tags = "accept"        # "accept" → W-{tag:03d}; "ignore" → tag not in registry is ignored
  [[identity.workers]]
  tag_id = 7
  worker_id = "W-002"            # e.g. a replacement helmet tag for the same worker
  ```
- No names or personal data in the repo; `worker_id` is the only identifier.
- Tracks not yet bound to a tag are **unidentified**; they are labelled `cam:track` on screen
  and never emitted to the dashboard.

### 3-2. Work sessions (replaces "new worker after absence")
- Each worker has sessions. A **new session** starts when the worker reappears after being
  absent from *all* cameras for ≥ `session_gap_min` (default 15 min, config).
- `session_id = "{worker_id}/{n}"`, `n` counting from 1 per run.
- `work_time` accumulates per session (a long break restarts the count). `worker_id` never changes.

### 3-3. Track binding (behavior kept from legacy)
- Bind a track after `TAG_BIND_VOTES` (2) reads of the same tag; older votes decay ×0.8;
  switching tag needs a margin of 3.0.
- If two tracks in one camera bind to the same worker, keep the one with the most recent tag read.
- An unidentified track lost and replaced nearby within `RELINK_S` (3 s) / `RELINK_DIST` is
  merged (its first-seen time and pending time carry over). Not applied to bound tracks.
- The resolver emits events: `Bound`, `Merged`, `Released`, `Expired`, `SessionStarted`.

### 3-4. Splitting the legacy `WorkforceHub`

| Legacy behavior | New home |
|---|---|
| Tag voting, switch, same-camera duplicate release, relink | `identity/` |
| Absence gap | `identity/` → session events (§3-2) |
| Pending time before binding is credited retroactively; dropped if never bound | `work_time/ledger.py` (per-track pending buffer, driven by identity events) |
| Same worker on several cameras → time counted once (`IntervalSet`) | `work_time/` |
| Representative level = camera with the largest body height | `workload/` → reflected in `WorkloadSample` |
| `dt_cap = max(1 s, period × 3)` | `work_time/` |

---

## 4. Layers, scoring and fusion

### 4-1. One tick (per camera, default 6 Hz)

```
frame ─▶ PersonTracker.track()            → [(track_id, box)]
      ─▶ AprilTagDetector.detect_on_head  → tag read per track (closest to box center)
      ─▶ PoseEstimator.estimate           → 12 joints + visibility per track
      ─▶ IdentityResolver.update(...)     → {TrackKey: WorkerId | None} + events     [shared, locked]
      ─▶ WorkloadLayer.update(...)        → per-track intensity / level
                                            → [WorkloadSample(track, t0, t1, level, body_h)]   (1)
      ─▶ WorkTimeLayer.ingest(samples, assignments, events)                                     (2)
SystemPipeline (all cameras, periodic)
      ─▶ SkinTempLayer.scores(workers)    (3) dummy
      ─▶ WbgtLayer.scores(workers)        (4) dummy, site-wide value applied to every worker
      ─▶ FusionPolicy.combine(...)        → risk index per worker, 0–100 or UNAVAILABLE
      ─▶ SceneState ─▶ viz compositor(OverlayOptions) ─▶ one video frame
```

### 4-2. Score object

```python
class ScoreStatus(StrEnum):
    OK = "ok"
    DUMMY = "dummy"              # produced by a dummy source/policy; never a real measurement
    UNAVAILABLE = "unavailable"  # no data, stale data, or source disconnected

@dataclass(frozen=True, slots=True)
class LayerScore:
    worker_id: str
    layer: LayerName             # "workload" | "work_time" | "skin_temp" | "wbgt"
    score: float | None          # 0–100; None iff status is UNAVAILABLE
    status: ScoreStatus
    policy_id: str               # e.g. "workload.level_table@provisional-v1"
    observed_at: datetime        # UTC
```

`policy_id` travels with every score, so the dashboard and logs always show which rule produced it.

### 4-3. Pluggable scoring policies

No layer hard-codes its score formula. Each layer turns raw state into a typed input and calls a
`ScoringPolicy`:

```python
class ScoringPolicy(Protocol[InputT]):
    policy_id: str
    basis: str                   # "provisional" or a reference (standard / paper / team decision)
    def score(self, value: InputT) -> float | None: ...
```

- Policies are registered by name and chosen in config:
  ```toml
  [scoring.workload]
  policy = "level_table"
  params = { light = 30, moderate = 60, heavy = 90 }

  [scoring.work_time]
  policy = "linear_ramp"
  params = { zero_at_s = 0, full_at_s = 7200 }
  ```
- Replacing a provisional rule with an evidence-based one = add a new policy class (with its own
  tests and a `basis` citation, e.g. ISO 7243 metabolic-rate classes, ACGIH work/rest tables) and
  change one config line. Layers, fusion, viz and the dashboard contract do not change.
- Each policy has unit tests for its boundaries and clamping.

### 4-4. Provisional policies (current decision)

| Layer | Raw state | Policy | Score |
|---|---|---|---|
| (1) workload | current representative level of the worker | `level_table` (provisional) | LIGHT → 30, MODERATE → 60, HEAVY → 90. Level still being measured, or worker not seen for > `stale_s` → UNAVAILABLE |
| (2) work_time | accumulated work seconds in the current session | `linear_ramp` (provisional) | 0 s → 0 … 7200 s (2 h) → 100, clamped |
| (3) skin_temp | dummy relative deviation (°C) per worker | `dummy` | Dummy score, status DUMMY. Fewer than 2 identified workers → UNAVAILABLE (relative deviation needs a comparison group) |
| (4) wbgt | dummy site WBGT (°C) | `dummy` | Dummy score, status DUMMY |

Dummy values (both the raw reading and the score) are deterministic: a constant or a slow sine
wave plus seeded noise, so runs and tests are reproducible.

### 4-5. Dummy sources and the "no simulated values" rule

- Dummy sources implement the same Protocol as the future real sources
  (`WbgtSource.read() -> WbgtReading | None`, `SkinTempSource.read(workers) -> ...`).
  Switching to real hardware = `source = "esp32"` / `source = "lepton"` in config.
- Dummy is used only when config says `source = "dummy"` explicitly. The default is
  `source = "none"` → the layer is UNAVAILABLE.
- Every dummy output carries status `DUMMY` and a `SourceHealth` entry marked dummy; the video
  shows a "DUMMY" badge. A dummy source is never used to hide a disconnected real sensor.

### 4-6. Fusion

```python
class FusionPolicy(Protocol):
    policy_id: str
    def combine(self, scores: Mapping[LayerName, LayerScore]) -> RiskIndex: ...
```

- `WeightedSumStrict` (current): `risk = Σ wᵢ·scoreᵢ`, `wᵢ ∈ [0, 1]`, `Σ wᵢ = 1` (validated at load).
- Provisional weights: 0.25 each, in config.
- **Any layer UNAVAILABLE → risk index UNAVAILABLE**, listing the missing layers.
- If any input is DUMMY, the result is computed but its status is `DUMMY` (shown on video and
  passed to the dashboard).
- Consequence: with dummy sources off (default), the risk index stays UNAVAILABLE until the WBGT
  and thermal hardware exists. Turn dummies on for demos.
- Not decided yet (team discussion): weight renormalization when a layer is missing, and an
  override floor (e.g. any layer ≥ 90 sets a minimum). Both fit as new `FusionPolicy` classes.

---

## 5. Shared-module principles

- **Protocol injection**: `PersonTracker`, `PoseEstimator`, `FallModel`, `WbgtSource`,
  `SkinTempSource`, `ScoringPolicy`, `FusionPolicy`, `Clock`. Tests use fakes, no models needed.
- **Style**: `@dataclass(frozen=True, slots=True)`, `StrEnum`, timezone-aware UTC `datetime` for
  anything leaving the process, monotonic seconds internally, ruff line length 100.
- **Language**: comments, docstrings, log messages, README and docs in English. On-video labels
  keep en/ko/vi translations (default en).
- **Threads**: one thread per camera; MediaPipe/YOLO instances per camera (as in legacy). Only the
  identity resolver and the work-time ledger are shared, behind a lock.
- **Config**: legacy constants → per-module `*Config` dataclasses (defaults = legacy values) +
  TOML overrides. All paths from config / `.env`.
- **Process model**: one process, N camera threads, shared identity — needed so the same worker is
  recognized across cameras. (Shaun's pattern is one worker process per camera; revisit when
  merging into `apps/worker`.)
- **Contract with Shaun**: `WorkerDetection`, `WorkloadObservation`, `LayerScore` as in
  `INTEGRATION_CONTRACT.md` §3 (with `status`, `policy_id`, `session_id`; requested dashboard changes in §5).
  `detect_workers(frame, camera_id) -> list[WorkerDetection]` is a method of the stateful
  identity service (tracking and tag voting keep state).

---

## 6. Unified visualization

Today: work intensity writes one video per camera plus a Qt window; fall detection has its own
cv2 window/video. New: **one video** with all cameras (mosaic) and only the selected information.

```python
@dataclass(frozen=True, slots=True)
class OverlayOptions:
    person_box: bool = True     # box colored by intensity level
    skeleton: bool = True       # 12-joint skeleton
    apriltag: bool = True       # tag outline
    worker_label: bool = True   # worker_id / session
    workload: bool = True       # level + intensity value + score
    work_time: bool = True      # accumulated time + score
    skin_temp: bool = False     # deviation + score (DUMMY badge)
    wbgt: bool = True           # site WBGT in the header (DUMMY badge)
    risk: bool = True           # per-worker risk bar or UNAVAILABLE
    fall: bool = False          # fall boxes
    hud: bool = True            # camera name, analysis rate, "too slow" warning
    panel: bool = True          # side table of workers (replaces the Qt live log)
    lang: str = "en"            # en / ko / vi
```

- Each overlay is a single `draw(img, state, options)` function; the compositor calls the enabled
  ones in a fixed z-order.
- Control: config defaults → CLI (`--show risk,wbgt --hide skeleton`) → runtime hotkeys in the
  MVP viewer (number keys per overlay, `p` panel, `h` help).
- `--record out.mp4` saves exactly the composited frame shown on screen.
- Disabled layers and UNAVAILABLE values render as "N/A"; nothing is ever invented.

---

## 7. Environment and dependencies (verified first, in Phase 0)

| Item | Legacy work_intensity (installed) | Legacy fall_detection | Target (CLAUDE.md / Shaun's repo) |
|---|---|---|---|
| Python | 3.10.11 | 3.10.11 | **3.12** |
| mediapipe | **1.2.2** | 0.10.14 | 0.10.14 (+ protobuf 4.25.3) |
| OpenCV | opencv-python + opencv-contrib-python 5.0.0.93 **both** | 3 variants mixed | exactly one |
| numpy | 2.2.6 | 2.2.6 | `<2` |
| torch | 2.14.1 | — | 2.2.2 CPU |

Steps:
1. Install Python 3.12 and uv on this PC (neither is present: `python` is 3.10.11, no `uv`).
2. Check Shaun's pins on 3.12 / Windows: mediapipe 0.10.14 cp312 wheel, the
   `mp.tasks.vision.PoseLandmarker` API used by the legacy code, `cv2.aruco.ArucoDetector`
   (in core OpenCV since 4.7), ultralytics ≥ 8.3 for yolo11n.
3. One OpenCV package only: mediapipe wants contrib, ultralytics wants opencv-python → pin one via
   uv `override-dependencies` and assert aruco is importable in a test.
4. If a pin fails, record the alternative and confirm with Soohwan before changing it.

Models: `scripts/fetch_models.py` downloads `yolo11n.pt` and `pose_landmarker_lite.task` from the
official sources into `HEATGUARD_MODELS_DIR`.

---

## 8. Phases

Phases 0–5 target the W1-04 deadline (12/04); the rest follows.

| Phase | Work | Done when |
|---|---|---|
| 0 | Environment check (§7), `git init`, root `pyproject.toml` (uv workspace), ruff/pytest, `.env.example`, README skeleton | `uv sync` ok, empty `pytest` and ruff pass |
| 1 | `heatguard-core`: types, score/status, config, clock | unit tests |
| 2 | `heatguard-vision`: camera, person, pose, apriltag (+generate), identity (§3), `detect_workers` | tag detection test on generated tags; identity scenario tests with fake tracks; `mvp/run_apriltag.py` works on a webcam |
| 3 | `layers/workload`, `layers/work_time`, `scoring.py` + provisional policies | MotionState / IntervalSet / retro-credit / multi-camera dedup / session tests; policy boundary tests; `run_workload.py` (with `--tune`), `run_work_time.py` |
| 4 | `layers/skin_temp`, `layers/wbgt` (dummy), `fusion.py` | dummy reproducibility, UNAVAILABLE propagation, weight validation tests; `run_*_dummy.py` |
| 5 | `heatguard-viz` + `heatguard-pipeline` + `mvp/run_system.py` | two cameras (or two files) → one video; overlay toggles work; worker CSV matches the legacy columns |
| 6 | `fall` adapter + `run_fall.py`, `scripts/train_fall.py` | fall boxes drawn with the existing weights |
| 7 | README (install, run, acceptance: reproducible on Shaun's machine), finalize `INTEGRATION_CONTRACT.md` in English, list of requested changes for Shaun | — |
| 8 | Later: `apps/worker` writing to Shaun's EventStore / SourceHealthStore | — |

Commits and pushes happen at phase boundaries, after Soohwan's confirmation.

---

## 9. Tests

- **Pure logic** (no models, CI-safe): IntervalSet, LevelTimes, MotionState (synthetic keypoints:
  standing, walking, arm work), level classification, identity (bind, switch, relink, sessions,
  same-camera duplicates), work-time ledger (retro-credit, multi-camera dedup, dropped pending),
  scoring policies, dummy sources, fusion (strict UNAVAILABLE, dummy flag), compositor per option.
- **OpenCV only**: detect tags produced by `generate.py` after rotation / scaling / noise.
- **Model-dependent** (`@pytest.mark.models`, skipped if models are missing): YOLO / MediaPipe
  smoke tests.
- **Legacy parity (one-off, outside the repo)**: feed the same raw recording to the legacy and new
  code in deterministic mode and compare per-worker level times. The script stays outside the
  repo, so the new system never depends on legacy code. Needs a raw clip without overlays
  (on hold, §11).

---

## 10. Excluded / cautions

- **Secrets**: the legacy `discord_notification.py` has two Discord webhook URLs hard-coded. Never
  copied into the new repo. If that file was ever shared, the webhooks should be regenerated.
- The legacy folder is already in `.gitignore`.
- Models, videos, datasets are ignored (`*.pt`, `*.mp4`); add `*.task`.
- PySide6, tkinter, discord-webhook are dropped. pygrabber (camera names, Windows only) is optional.
- Presentation-video scripts are out of scope.

---

## 11. Decisions

| # | Topic | Decision |
|---|---|---|
| 1 | worker_id | Stable `W-{tag:03d}` + optional registry override; absence gap starts a new **session**, not a new worker (§3) |
| 2 | Multi-camera process model | One process, N camera threads, shared identity (§5) |
| 3 | UNAVAILABLE in fusion | Any layer UNAVAILABLE → risk index UNAVAILABLE. Revisit with the team |
| 4 | Layer scores / weights | Provisional pluggable policies (§4-3, §4-4); equal weights 0.25 |
| 5 | Fall weights distribution | On hold |
| 6 | Raw clip for legacy parity check | On hold |
| 7 | GitHub repo name / visibility | On hold |
