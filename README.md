# HeatGuard — Multimodal Heatstroke Warning & Supervisor Dashboard

Heat-stroke early warning for indoor/outdoor workers (G-TIP 2026). This unified repository combines:

- **`libs/` & `mvp/` (CV & Risk Engine):** AprilTag worker identification (`W-00N` IDs & sessions), 4 pre-detection risk layers (`workload`, `work_time`, `skin_temp`, `wbgt`), strict fusion into a 0–100 heat-risk index, a fall-model adapter, and a composited multi-camera demo video.
- **`apps/` & `firmware/` (Field Pilot Stack & Carbon Dashboard):** FastAPI backend (`apps/api`), Carbon React supervisor workspace with live WebRTC preview and Round 3 indoor/outdoor demo replay (`apps/web`), fall & workload workers (`apps/worker`), and ESP32-S3 environmental sensor firmware (`firmware/esp32-env-sensor`).

Contract and roadmap between the CV pipeline and dashboard: [`docs/INTEGRATION_CONTRACT.md`](docs/INTEGRATION_CONTRACT.md), [`docs/MIGRATION_PLAN.md`](docs/MIGRATION_PLAN.md), [`docs/STRUCTURE_PROPOSAL.md`](docs/STRUCTURE_PROPOSAL.md), and [`docs/system-architecture.md`](docs/system-architecture.md).

## Status

| Part | State |
|---|---|
| (1) Work intensity — MediaPipe pose → light / moderate / heavy | working; thresholds provisional |
| (2) Total work time per worker and session | working |
| (3) Skin-temperature deviation (FLIR Lepton) | **dummy source only** (CV) / synthetic 32×24 IR demo (dashboard) |
| (4) WBGT (ESP32 station / Liljegren / Stull) | live ESP32 + Open-Meteo proxy + calibrated meter in `apps/api`; dummy source in `libs/` |
| Worker ID (AprilTag) | working on synthetic frames and in tests; raw footage check pending |
| Fall detection & alerting | working in `apps/worker` + adapter in `libs/heatguard-vision` |
| Carbon Supervisor Dashboard (`apps/web`) | working (live WebRTC, indoor/outdoor simulation, two-angle & outdoor demo replay) |
| Contract §5 wiring (`Event.worker_id`, `GET /workers`) | next step (after this baseline merge) |

**No simulated values for real sensors.** Both the CV stack (`UNAVAILABLE` vs `DUMMY` with `*` / badge) and the dashboard stack (`unknown` vs explicitly labeled simulation/proxy) keep missing hardware visible rather than fabricating normal readings.

## Layout

```
libs/                      uv workspace packages, pure logic (no windows)
  heatguard-core/          shared types, config loader, clock; numpy only
  heatguard-vision/        camera sources, YOLO+ByteTrack, MediaPipe pose, AprilTag, identity, fall adapter
  heatguard-risk/          the 4 layers + scoring policies + fusion; does not import vision
  heatguard-viz/           frame overlays, multi-camera compositor, recorder
  heatguard-pipeline/      N camera threads + shared identity/layers + fusion; no UI
apps/                      field-pilot runtime applications
  api/                     FastAPI: auth, event store, WBGT heat screening, SSE, notifications, demo replay
  web/                     Carbon Design System React/Vite supervisor dashboard
  worker/                  FallWorker & WorkloadWorker processes + replay evaluation
mvp/                       standalone CV demos per feature (OpenCV windows only here)
firmware/                  ESP32-S3 temperature/humidity telemetry node (ESP-IDF)
assets/demo-replay/        prepared indoor/outdoor MP4 excerpts, track manifest, SHA256SUMS
config/                    heatguard.example.toml and mediamtx.yml
scripts/                   fetch_models.py, train_fall.py, run-dev.sh
docs/                      integration contract, architecture, MVP guide, runbooks
```

Dependency rules: `libs` never import `apps` or `mvp`; `heatguard-core` has no heavy dependencies; `heatguard-risk` does not import `heatguard-vision`, OpenCV, torch, or mediapipe (enforced by tests).

## Requirements

- Python **3.12** and [uv](https://docs.astral.sh/uv/)
- Node.js + [pnpm](https://pnpm.io/) (for `apps/web`)
- Optional for live RTSP/video replay: Docker (MediaMTX) and FFmpeg
- A webcam (or video files) for CV demos; printed AprilTags (`tag36h11`) for worker IDs

## Setup

```bash
# 1. Python 3.12 + all workspace & app packages (creates .venv)
uv python install 3.12
uv sync --group dev

# 2. Web dashboard dependencies
pnpm --dir apps/web install --frozen-lockfile

# 3. Local environment & config
cp .env.example .env                                     # Windows: copy .env.example .env
cp config/heatguard.example.toml config/heatguard.toml   # optional, see docs/MVP_GUIDE.md

# 4. CV models: YOLO11n (persons) and MediaPipe Pose Landmarker lite
uv run python scripts/fetch_models.py
```

The fall-model weights are not public. Place `fall_detection_best.pt` or `mixed_100_epoch_09072026.pt` into `models/` (or set `FALL_MODEL_PATH` in `.env` / `[fall] model` in `config/heatguard.toml`).

Notes:
- `opencv-python` is disabled in `pyproject.toml`; `opencv-contrib-python` provides `cv2` (including `cv2.aruco`). Never install both.
- Standardized pins across `libs/` and `apps/`: `numpy<2`, `torch==2.2.2` (CPU on Linux/Windows), `mediapipe==0.10.18`, `protobuf==4.25.3`.

## Run

### 1. CV & Risk Pipeline Demos (`mvp/`)

Full flag/hotkey reference: [`docs/MVP_GUIDE.md`](docs/MVP_GUIDE.md).

```bash
uv run python mvp/run_system.py                             # webcam 0 (or cameras in config)
uv run python mvp/run_system.py --dummy-sensors             # dummy skin temp + WBGT -> risk index
uv run python mvp/run_system.py --fall                      # + fall-model boxes
uv run python mvp/list_cameras.py                           # connected webcams + snapshots
uv run python mvp/run_apriltag.py                           # worker IDs from helmet tags
uv run python mvp/run_workload.py --tune --save             # tune workload thresholds -> config
uv run python mvp/run_work_time.py                          # IDs + intensity + work time
```

### 2. Supervisor Dashboard & Indoor/Outdoor Simulation (`apps/` + `scripts/run-dev.sh`)

Run the indoor or outdoor simulated workspace without cameras, sensors, or Docker, then open `http://localhost:5173`:

```bash
# Configure SUPERVISOR_USERNAME and SUPERVISOR_PASSWORD in .env first
bash scripts/run-dev.sh --simulate indoor
bash scripts/run-dev.sh --simulate outdoor
```

To run the full live/video stack (MediaMTX + FastAPI + Vite + FallWorker + WorkloadWorker):

```bash
bash scripts/run-dev.sh --demo-video assets/demo-replay/outdoor-wide.mp4 --simulate outdoor
```

Each simulation stores demo alerts separately under `var/demo/<environment>` and disables external notifications. See [`docs/pilot-runbook.md`](docs/pilot-runbook.md), [`docs/local-operations.md`](docs/local-operations.md), and [`assets/demo-replay/README.md`](assets/demo-replay/README.md) for details.

## Checks

```bash
uv run ruff check .
uv run pytest                       # tests needing downloaded models are skipped if missing
pnpm --dir apps/web build
```

## Safety Boundary

This software is not a medical device and does not determine worker fitness, work authorization, or emergency response. Field deployment remains **NO-GO** until the evidence and signatures in [`docs/evaluation-and-go-no-go.md`](docs/evaluation-and-go-no-go.md) and [`docs/pilot-runbook.md`](docs/pilot-runbook.md) are complete.

## Data attribution

The fall-detection model was trained on Roboflow Universe datasets (CC BY 4.0):
- heartbroker. *Fall Down Dataset*. https://universe.roboflow.com/heartbroker/fall-down-boaou
- Jucy. *fall down Dataset*. https://universe.roboflow.com/jucy-yz4re/fall-down-70epg
- white. *fall down Dataset*. https://universe.roboflow.com/white-ix4zv/fall-down-itrei
