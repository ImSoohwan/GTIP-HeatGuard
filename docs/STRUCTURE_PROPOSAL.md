# Repo Structure Proposal — gtip-2026-wbgt

Reviewed: `alaireselene/gtip-2026-wbgt` @ `3bb921b` (2026-12-03)

## Verdict: the current structure is good — it just needs a shared library layer

**What already works well (keep it)**
- Monorepo split by runtime: `apps/api` (FastAPI), `apps/web` (React/Vite), `apps/worker` (fall inference), `firmware/` (ESP32)
- One `pyproject.toml` + `uv.lock`, ruff, pytest with tests per app
- Clear safety rules: no simulated fallback (`UNAVAILABLE`), SQLite as source of truth, raise-only remote weather
- Good docs (`system-architecture.md`, `evaluation-and-go-no-go.md`)

**What blocks us from adding AprilTag / workload / thermal / risk fusion**
1. **No shared library layer.** Domain logic lives inside apps: WBGT math is in `apps/api/.../heat.py`, YOLO + confirmation in `apps/worker/wbgt_worker/`. New modules have no neutral home.
2. **Worker imports API internals** (`wbgt_worker/capture.py` → `wbgt_pilot.source_health`). That coupling is wired with `PYTHONPATH` hacks rather than installed packages.
3. **No place for pre-detection** (4 layers → weighted 0–100 heat-risk index) or per-worker identity (AprilTag Worker ID).
4. **Single-camera assumption** (`camera-01` everywhere); we need multi-camera + Worker ID.
5. **macOS-only dev tooling** (`run-dev.sh` uses lsof/bash, hard-coded `/Users/sonnt/...` model path). Soohwan develops on Windows.
6. **Python version:** repo requires 3.12; Soohwan's code ran on 3.10. → We standardize on **3.12** (check `mediapipe==0.10.14` + `protobuf==4.25.3` on 3.12 / Windows).

## Proposed structure

```
gtip-2026-wbgt/
├─ libs/                         # uv workspace packages — pure logic, importable, testable alone
│  ├─ heatguard-core/            # shared types: WorkerId, Detection, LayerScore, SourceHealth, clock/config
│  ├─ heatguard-vision/          # camera-side algorithms
│  │   ├─ apriltag/              # tag detection + cross-camera Worker ID      (Soohwan)
│  │   ├─ workload/              # MediaPipe pose → Light/Moderate/Heavy       (Soohwan)
│  │   ├─ fall/                  # YOLO model + track confirmation             (moved from worker)
│  │   └─ thermal/               # Lepton ROI, RGB→IR homography, skin-temp deviation
│  └─ heatguard-risk/            # pre-detection scoring
│      ├─ wbgt.py                # pure WBGT functions (moved from api heat.py)
│      ├─ layers.py              # each layer → 0–100
│      └─ fusion.py              # Σ wᵢ·scoreᵢ (Σwᵢ=1) + override rules
├─ apps/                         # thin runtimes — wiring, I/O, persistence only
│  ├─ api/                       # FastAPI: auth, event store, endpoints (imports libs)
│  ├─ web/                       # dashboard
│  ├─ worker/                    # long-running: fall_worker, predetection_worker
│  └─ edge-thermal/              # RPi + Lepton capture → API
├─ mvp/                          # standalone demos per function (webcam, cv2.imshow OK here only)
│  ├─ run_apriltag.py  run_workload.py  run_fall_replay.py  run_thermal.py  run_risk_demo.py
├─ eval/                         # evaluate_replays.py + Metrics Gate scripts (M-01..M-09)
├─ firmware/esp32-env-sensor/
├─ config/  docs/  plans/  scripts/
└─ pyproject.toml                # root = uv workspace
```

### Dependency rules
- `libs` never import `apps` or `mvp`. `apps` and `mvp` import only `libs`.
- `heatguard-core` has no heavy deps (no torch/mediapipe) so the API stays light.
- Each lib has its own `tests/`; `pytest libs/heatguard-vision` tests one function in isolation.
- No UI code (`imshow`, windows) inside `libs`; only in `mvp/`.

This satisfies both agreed goals: **every function testable alone** (`mvp/` + per-lib tests) and **everything runs as one system** (`apps/` import the same libs).

## Migration plan (no big-bang rewrite)
1. **Dec 04 (Soohwan):** add `libs/heatguard-core` + `libs/heatguard-vision` (apriltag, workload) and `mvp/` demos. Existing `apps/` untouched → Shaun's tests stay green.
   AprilTag public API, e.g. `detect_workers(frame, camera_id) -> list[WorkerDetection]`.
2. **W2 (Shaun):** move `source_health` → core, fall model/confirmation → `heatguard-vision/fall`, WBGT pure functions → `heatguard-risk`; drop `PYTHONPATH` hacks; wire Worker ID into Monitor (W2-01).
3. **Later:** `predetection_worker` + `fusion.py`; `edge-thermal` after Lepton bring-up (W4).
4. Cross-platform dev: model path via `.env` only, add a Python/uv launcher or Windows notes next to `run-dev.sh`.
