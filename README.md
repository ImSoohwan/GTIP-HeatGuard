# HeatGuard — CV side

Heat-stroke early warning for outdoor workers (G-TIP 2026). This repository holds the
computer-vision side:

- **worker identification** with helmet AprilTags (stable `W-002` style IDs, work sessions),
- the four **pre-detection risk layers** (0–100 each) and their **fusion** into one heat-risk
  index,
- a **fall-model adapter** (per-frame boxes only),
- one **composited demo video** for all cameras, with every overlay toggleable.

It is built to be merged into [`gtip-2026-wbgt`](https://github.com/alaireselene/gtip-2026-wbgt)
and uses the same tooling and style (uv workspace, Python 3.12, ruff, pytest, frozen/slots
dataclasses, `Protocol` injection). What the dashboard needs from it is described in
[`docs/INTEGRATION_CONTRACT.md`](docs/INTEGRATION_CONTRACT.md); the design and phase plan are in
[`docs/MIGRATION_PLAN.md`](docs/MIGRATION_PLAN.md).

## Status

| Part | State |
|---|---|
| (1) Work intensity — MediaPipe pose → light / moderate / heavy | working; thresholds still provisional |
| (2) Total work time per worker and session | working |
| (3) Skin-temperature deviation (FLIR Lepton) | **dummy source only** (no hardware yet) |
| (4) WBGT (ESP32 station) | **dummy source only** (not connected yet) |
| Layer scores, fusion | **provisional** rules (team decision 2026-12-03), easy to replace |
| Worker ID (AprilTag) | working on synthetic frames and in tests; check on raw footage pending |
| Fall model | adapter only; confirmation and alerting stay in the dashboard worker |
| Dashboard writer (`apps/worker`) | not yet (after the dashboard adds worker fields, see the contract) |

**No simulated values for real sensors.** A sensor layer without a source is `UNAVAILABLE`, and
so is the fused index. Dummy data is used only when the config says `source = "dummy"`; every
such value carries status `DUMMY` and is shown with a `*` / "DUMMY" badge. Skin temperature is a
deviation from the *other* workers, so it needs two workers in view; only for demos with the dummy
source, `--dummy-sensors` compares a lone worker with a fixed baseline instead
(`[skin_temp] dummy_solo_baseline_c`).

## Layout

```
libs/                      uv workspace packages, pure logic (no windows)
  heatguard-core/          shared types (WorkerDetection, LayerScore, RiskIndex, SourceHealth,
                           SceneState), config loader, clock; numpy only
  heatguard-vision/        camera sources, person tracking (YOLO + ByteTrack), pose (MediaPipe),
                           AprilTag, worker identity, fall-model adapter
  heatguard-risk/          the 4 layers + scoring policies + fusion; does not import vision
    layers/workload/       (1) work intensity
    layers/work_time/      (2) accumulated work time
    layers/skin_temp/      (3) skin-temperature deviation (source Protocol + dummy)
    layers/wbgt/           (4) WBGT (source Protocol + dummy)
  heatguard-viz/           overlays drawn onto frames, compositor (one video), recorder
  heatguard-pipeline/      N camera threads + shared identity/layers + fusion; no UI
mvp/                       standalone demos per feature (OpenCV windows only here)
scripts/                   fetch_models.py, train_fall.py
config/                    heatguard.example.toml (copy to heatguard.toml)
docs/                      MIGRATION_PLAN.md, INTEGRATION_CONTRACT.md
```

Dependency rules: `libs` never import `mvp`; `heatguard-core` has no heavy dependencies;
`heatguard-risk` does not import `heatguard-vision`, OpenCV, torch or mediapipe (enforced by a
test).

## Requirements

- Python **3.12** and [uv](https://docs.astral.sh/uv/)
- Windows, macOS or Linux; CPU only (no GPU needed)
- A webcam (or video files) for the vision demos; printed AprilTags (`tag36h11`) for worker IDs

## Setup

```bash
# 1. uv (any one of these)
pip install uv
# or: https://docs.astral.sh/uv/getting-started/installation/

# 2. Python 3.12 + all packages (creates .venv)
uv python install 3.12
uv sync

# 3. local settings
cp .env.example .env                                     # Windows: copy .env.example .env
cp config/heatguard.example.toml config/heatguard.toml   # optional, see "Configuration"

# 4. models: YOLO11n (persons) and MediaPipe Pose Landmarker lite, from the official sources
uv run python scripts/fetch_models.py
```

The fall-model weights are not public. To use the fall overlay, copy the weights file into
`models/` (default name `mixed_100_epoch_09072026.pt`, or set `[fall] model` in the config).

Notes:
- `opencv-python` is disabled in `pyproject.toml`; `opencv-contrib-python` provides `cv2`
  (including `cv2.aruco`). Never install both.
- Pinned to match the main repo: `numpy<2`, `torch==2.2.2` (CPU), `mediapipe==0.10.14`,
  `protobuf==4.25.3`.
- Paths come from `.env` (`HEATGUARD_MODELS_DIR`, `HEATGUARD_CONFIG`, `HEATGUARD_OUTPUT_DIR`);
  nothing is hard-coded to one machine.

## Run

Short visual reference for every demo, flag, hotkey and config key:
[`docs/MVP_GUIDE.md`](docs/MVP_GUIDE.md).

### Whole system

```bash
uv run python mvp/run_system.py                             # webcam 0 (or the cameras in the config)
uv run python mvp/run_system.py --source 0 --source 1       # two webcams
uv run python mvp/run_system.py --source rtsp://127.0.0.1:8554/cam1
uv run python mvp/run_system.py --dummy-sensors             # dummy skin temp + WBGT -> risk index
uv run python mvp/run_system.py --fall                      # + fall-model boxes
uv run python mvp/run_system.py --show skin_temp --hide skeleton --lang ko

# video files, analyzed at video time (reproducible, independent of machine speed)
uv run python mvp/run_system.py --source a.mp4 --source b.mp4 --every-frame --dummy-sensors \
    --no-window --record system.mp4 --csv work_time.csv
```

One window shows a header (site WBGT, clock), all cameras in a grid and a worker panel (session,
where, level, work time, every layer score and the risk index). Each camera has a HUD with the
measured analysis rate; "Too slow" means the machine cannot keep the configured rate.

Keys: `1`–`0` toggle overlays (person box, skeleton, AprilTag, worker label, workload, work time,
skin temp, WBGT, risk, fall), `u` HUD, `p` panel, `l` language (en / ko / vi), `h` help,
`q` / `Esc` quit.

Score text: `47` = real, `47*` = from dummy input, `N/A` = unavailable. Layer abbreviations:
`WL` workload, `WT` work time, `SK` skin temperature, `WB` WBGT.

At the end the script prints camera status, sessions and the risk per worker; `--csv` writes the
per-session work times with the legacy columns plus `session_id`:

```
worker_id,april_tag,total_work_time,low_intensity_time,mid_intensity_time,high_intensity_time,session_id
W-002,tag_2,01:01:00,00:01:00,01:00:00,00:00:00,W-002/1
```

### One feature at a time

Every vision demo takes `--source` (webcam index, file or `rtsp://` URL), `--every-frame`,
`--rate`, `--record out.mp4` and `--no-window`.

```bash
uv run python mvp/list_cameras.py                           # connected webcams: index, size, snapshot
uv run python mvp/make_tags.py --ids 0 1 2 3 --size-mm 80   # printable tags -> var/output/tags/
uv run python mvp/run_apriltag.py                           # worker IDs from helmet tags
uv run python mvp/run_workload.py                           # (1) light / moderate / heavy
uv run python mvp/run_workload.py --tune                    #     threshold sliders + 10 s averages
uv run python mvp/run_workload.py --tune --save             #     ... written to config/heatguard.toml
uv run python mvp/run_work_time.py                          # (2) IDs + intensity + work time
uv run python mvp/run_skin_temp_dummy.py                    # (3) dummy source, simulated clock
uv run python mvp/run_wbgt_dummy.py                         # (4) dummy source + fused index
uv run python mvp/run_fall.py --source samples/             # fall model on images / video / webcam
uv run python mvp/run_fall.py --tune --save                 #     confidence slider -> [fall] confidence
```

With `--tune`, the final values are printed as TOML on exit; `--save` writes only those keys into
the config file (comments are kept; a missing file is created from the example).

Print tags at 100 % ("actual size") and keep the white border. Tag *N* becomes worker `W-00N`
unless the config maps it differently.

## Configuration

One TOML file, `config/heatguard.toml` (git-ignored; start from
[`config/heatguard.example.toml`](config/heatguard.example.toml), which documents every key).
Omitted keys keep their defaults, unknown keys are errors, command-line flags override the file.

| Section | What |
|---|---|
| `[[cameras]]` | `camera_id`, `source` (index / file / RTSP URL), `name`, requested resolution |
| `[analysis]` | analysis rate (6 Hz), video-time mode, sensor polling, fall model on/off |
| `[person]` `[pose]` `[apriltag]` `[fall]` | models and detection parameters |
| `[identity]` | tag votes to bind, session gap (15 min), tag → worker overrides |
| `[workload]` `[work_time]` | thresholds and motion parameters (tune with `run_workload.py --tune`) |
| `[skin_temp]` `[wbgt]` | `source = "none"` (default, UNAVAILABLE) or `"dummy"` |
| `[scoring.*]` `[fusion]` | scoring policy per layer and fusion weights (equal 0.25 now) |
| `[overlay]` `[output]` | what the video shows, language, recording / CSV paths |

Scoring rules are named policies with parameters, e.g.
`workload.level_table@provisional(light=30,moderate=60,heavy=90)`; this `policy_id` travels with
every score, so a later evidence-based rule can replace a provisional one without code changes
elsewhere.

## Using it from the dashboard code

```python
from pathlib import Path

from heatguard_vision.identity import WorkerIdService
from heatguard_vision.person import YoloPersonTracker

service = WorkerIdService(tracker_factory=lambda cam: YoloPersonTracker(Path("models/yolo11n.pt")))
for frame in camera_frames:                            # your BGR frames of cam-0, in time order
    for w in service.detect_workers(frame, "cam-0"):
        print(w.worker_id, w.session_id, w.tag_id, w.box, w.confidence, w.observed_at)
```

`detect_workers` is stateful (tracking and tag votes build up over frames), so keep one service
for all cameras and feed each camera's frames in order. For the full layer + fusion output use
`heatguard_pipeline.build_system(config, paths)` and `SystemPipeline.snapshot()`, which returns a
`SceneState` with per-worker `LayerScore`s and the `RiskIndex`.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest                       # tests needing model files are skipped if they are missing
```

### Acceptance: reproduce on another machine

On a fresh clone (e.g. the dashboard machine):

1. `uv sync` and `uv run python scripts/fetch_models.py` finish without errors.
2. `uv run pytest` passes (including the `models` tests once the models are downloaded).
3. `uv run python mvp/run_system.py --source 0 --dummy-sensors` shows the composited window; a
   person wearing a printed tag gets a `W-00N` label within a few seconds, and the panel shows
   work time and scores. Without `--dummy-sensors` the risk index reads `N/A` (expected).

## Known limitations

- Workload thresholds (0.08 / 0.20 body heights per second) come from the legacy code and need
  re-tuning on raw footage (`run_workload.py --tune`).
- On a laptop CPU the full chain reaches about 4–9 Hz per camera depending on resolution and the
  number of cameras; the fall model roughly halves that.
- Tags are searched in the top 40 % of each person box (helmet tags, as in the legacy code).
  Set `[apriltag] head_fraction = 0.7` to include tags worn on the back.

## Data attribution

The fall-detection model was trained on Roboflow Universe datasets (CC BY 4.0):
- heartbroker. *Fall Down Dataset*. https://universe.roboflow.com/heartbroker/fall-down-boaou
- Jucy. *fall down Dataset*. https://universe.roboflow.com/jucy-yz4re/fall-down-70epg
- white. *fall down Dataset*. https://universe.roboflow.com/white-ix4zv/fall-down-itrei
