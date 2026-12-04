# HeatGuard MVP Guide

> Quick reference: setup → single-feature demos → whole system → tuning → config.
> All commands run from the repo root. `uv run python` = the project's Python 3.12.

**Contents:** [1 Setup](#1-setup) · [2 Demos](#2-single-feature-demos) ·
[3 Whole system](#3-whole-system) · [4 Flags](#4-flags) · [5 Hotkeys](#5-hotkeys) ·
[6 Tuning](#6-tuning) · [7 Config file](#7-config-file) · [8 Tests](#8-automated-tests) ·
[9 Troubleshooting](#9-troubleshooting)

---

## 1. Setup

One time per machine.

| # | Do | Command | ✅ OK when |
|---|---|---|---|
| 1 | Install uv | `pip install uv` | `uv --version` prints a version |
| 2 | Get the code | `git clone https://github.com/ImSoohwan/GTIP-HeatGuard.git` then `cd GTIP-HeatGuard` | folder exists |
| 3 | Python + packages | `uv python install 3.12` then `uv sync` | `.venv/` created, no errors |
| 4 | Local paths | `copy .env.example .env` (macOS/Linux: `cp`) | `.env` exists |
| 5 | Config | `copy config\heatguard.example.toml config\heatguard.toml` | optional (defaults are used without it) |
| 6 | Models | `uv run python scripts/fetch_models.py` | `models/yolo11n.pt`, `models/pose_landmarker_lite.task` |
| 7 | Fall weights | copy `mixed_100_epoch_09072026.pt` into `models/` | only for fall demos (not public) |
| 8 | Tags | `uv run python mvp/make_tags.py --ids 0 1 2 3` | PNGs in `var/output/tags/` |
| 9 | Check | `uv run pytest` | all passed |

| ⚠️ Rule | Why |
|---|---|
| Never `pip install opencv-python` | `opencv-contrib-python` is already installed; both together break `cv2` |
| Print tags at **100 % / actual size**, keep the white border | tag size and detection depend on it |
| Tag *N* on the helmet → worker `W-00N` | unless `[identity.workers]` maps it |

---

## 2. Single-feature demos

Each one runs alone. Webcam 0 by default; quit with `q` / `Esc`.

| Feature | Command | You should see |
|---|---|---|
| 📷 Camera list | `uv run python mvp/list_cameras.py` | index (`--source`) + size + snapshot of every webcam |
| 🏷️ Worker ID (AprilTag) | `uv run python mvp/run_apriltag.py` | `W-00N` above a person wearing tag *N* |
| 💪 (1) Workload | `uv run python mvp/run_workload.py` | box color = Light / Moderate / Heavy |
| ⏱️ (2) Work time | `uv run python mvp/run_work_time.py` | ID + level + time per level + scores |
| 🌡️ (3) Skin temp (dummy) | `uv run python mvp/run_skin_temp_dummy.py` | table, every value marked DUMMY |
| ☀️ (4) WBGT (dummy) | `uv run python mvp/run_wbgt_dummy.py` | WBGT + score + fused risk, all DUMMY |
| 🚨 Fall model | `uv run python mvp/run_fall.py --source <images or video>` | pink `FALL 0.xx` boxes |
| 🖨️ Tags | `uv run python mvp/make_tags.py --ids 0 1 2 --size-mm 80` | printable PNG + A4 sheets |

Score text everywhere: `47` real · `47*` from dummy input · `N/A` unavailable (no source).

---

## 3. Whole system

All cameras + 4 layers + risk index in **one window**.

| Goal | Command |
|---|---|
| Webcam 0 (or cameras in config) | `uv run python mvp/run_system.py` |
| + dummy skin temp & WBGT → risk score | `uv run python mvp/run_system.py --dummy-sensors` |
| + fall boxes | `uv run python mvp/run_system.py --dummy-sensors --fall` |
| Which cameras do I have? | `uv run python mvp/list_cameras.py` (prints the command below for you) |
| Two webcams | `uv run python mvp/run_system.py --source 0 --source 1` |
| RTSP camera | `uv run python mvp/run_system.py --source rtsp://127.0.0.1:8554/cam1` |
| Korean / Vietnamese labels | `--lang ko` / `--lang vi` |
| Video file → MP4 + CSV, no window | `uv run python mvp/run_system.py --source a.mp4 --every-frame --dummy-sensors --no-window --record out.mp4 --csv work_time.csv` |

**Screen layout**

| Area | Shows |
|---|---|
| Header | site WBGT, clock |
| Camera tiles | boxes, skeleton, tags, worker labels; HUD = camera name + analysis Hz (`Too slow` = PC can't keep up) |
| Worker panel | worker · session · camera · level · work time · `WL WT SK WB` scores · **Risk** |

| Abbr. | Layer |
|---|---|
| `WL` | (1) Workload |
| `WT` | (2) Work time |
| `SK` | (3) Skin temperature deviation |
| `WB` | (4) WBGT |

| Expected | Why |
|---|---|
| Risk = `N/A` without `--dummy-sensors` | skin temp + WBGT have no hardware yet → never faked |
| `SK` = `N/A` with 1 worker (normal mode) | deviation needs ≥ 2 workers; `--dummy-sensors` uses a fixed 34.0 °C baseline instead |
| `Unidentified` label | tag not read yet (needs 2 reads) |

---

## 4. Flags

### Common to the vision demos
`run_apriltag` · `run_workload` · `run_work_time` · `run_fall`

| Flag | Meaning | Default |
|---|---|---|
| `--source X` | webcam index / video file / `rtsp://` URL (`run_fall`: also image or folder) | `0` |
| `--camera-id ID` | camera name in output | `cam-0` |
| `--every-frame` | video: analyze every frame at video time (reproducible) | off (real time) |
| `--rate HZ` | analyses per second | `6` |
| `--record PATH` | save annotated video (`run_fall` on images: output folder) | off |
| `--no-window` | no preview window | off |

### `run_system.py`

| Flag | Meaning |
|---|---|
| `--config PATH` | config file (default: `config/heatguard.toml`) |
| `--source X` | camera; **repeat** for more cameras; replaces `[[cameras]]` |
| `--every-frame` | video files at video time |
| `--rate HZ` | analysis rate (default from config: 6) |
| `--dummy-sensors` | dummy skin temp + WBGT (demo only, shown as DUMMY) |
| `--fall` | run the fall model too |
| `--show a,b` / `--hide a,b` | overlays on / off at start (`all` ok); names in [§5](#5-hotkeys) |
| `--lang en\|ko\|vi` | label language |
| `--record PATH` | save the composited video |
| `--csv PATH` | per-session work times at the end |
| `--no-window` | no window (use with `--record`) |

### Feature-specific

| Script | Flag | Meaning | Default |
|---|---|---|---|
| `run_workload` | `--tune` | sliders: thresholds + body weight, 10 s averages | off |
| | `--save` | write final values to the config | off |
| | `--th-low-mid` / `--th-mid-high` | Light/Moderate · Moderate/Heavy threshold | from config |
| | `--body-weight` | whole-body vs. limb motion (0–1) | from config |
| | `--config PATH` | config file to read / save | `config/heatguard.toml` |
| `run_fall` | `--tune` / `--save` / `--config` | confidence slider / save / file | off |
| | `--conf` | confidence threshold (0–1) | from config (0.75) |
| | `--model` | weights file in `models/` | from config |
| | `--all-classes` | also draw non-fall boxes | off |
| `run_apriltag`, `run_work_time` | `--family` | tag family | `tag36h11` |
| `run_apriltag` | `--person-model` | person model | `yolo11n.pt` |
| `run_skin_temp_dummy` | `--source dummy\|none` · `--workers N` · `--minutes` · `--step-s` · `--seed` | | dummy · 3 · 30 · 120 · 0 |
| `run_wbgt_dummy` | `--source dummy\|none` · `--minutes` · `--step-s` · `--seed` | | dummy · 120 · 600 · 0 |
| `list_cameras` | `--max-index` · `--width` · `--height` · `--no-window` | probe 0..N-1 · requested size | 10 · 1920 · 1080 · off |
| `make_tags` | `--ids` · `--size-mm` · `--dpi` · `--family` · `--out-dir` | | 0–9 · 80 · 300 · tag36h11 · `var/output/tags` |

---

## 5. Hotkeys

`run_system.py` window only.

| Key | Toggles | Start |
|:-:|---|:-:|
| `1` | `person_box` — box per person | on |
| `2` | `skeleton` | on |
| `3` | `apriltag` — tag outline | on |
| `4` | `worker_label` — `W-00N` | on |
| `5` | `workload` — level + score | on |
| `6` | `work_time` | on |
| `7` | `skin_temp` | off |
| `8` | `wbgt` — header | on |
| `9` | `risk` | on |
| `0` | `fall` — fall boxes | off |
| `u` | `hud` — camera name, Hz | on |
| `p` | `panel` — worker table | on |
| `l` | language en → ko → vi | en |
| `h` | help | |
| `q` / `Esc` | quit (prints summary, writes CSV) | |

Other demos: `q` / `Esc` quit. `run_fall` on images: any key = next image.

---

## 6. Tuning

| What | How | Saved to |
|---|---|---|
| Workload thresholds + body weight | `uv run python mvp/run_workload.py --tune --save` | `[workload.thresholds]`, `[workload.motion]` |
| Fall confidence | `uv run python mvp/run_fall.py --tune --save` | `[fall] confidence` |
| Everything else | edit `config/heatguard.toml` by hand | — |

**Workload, step by step**

| # | Do |
|---|---|
| 1 | Run `run_workload.py --tune --save` |
| 2 | Worker does **light** work ~10 s → note `10 s average` |
| 3 | Same for **moderate**, then **heavy** |
| 4 | Move `light/moderate` slider **between** light and moderate averages; `moderate/heavy` between moderate and heavy |
| 5 | `q` → values printed + saved (only these keys change, comments kept) |
| 6 | Next run starts from the saved values |

**Fall confidence:** move `confidence x100` slider until real falls stay boxed and false boxes disappear → `q`.

| Case | Result |
|---|---|
| `--tune` without `--save` | values only printed on exit (copy them yourself) |
| `--save` without a config file | file created from the example first, then saved |
| `--save` without `--tune` | saves the start values (config + `--conf` / `--th-…` flags) |

**Hand-tuned keys**

| Key | Effect | Default |
|---|---|---|
| `[scoring.workload] params` | score per level | 30 / 60 / 90 |
| `[scoring.work_time] params` | 0 → 100 over `full_at_s` | 7200 s (2 h) |
| `[fusion] weights` | layer weights (sum = 1) | 0.25 each |
| `[apriltag] head_fraction` | tag search area (0.7 = back tags too) | 0.4 |
| `[identity] bind_votes` | tag reads to bind a worker | 2 |
| `[identity] session_gap_min` | absence that starts a new session | 15 min |
| `[person] confidence` / `image_size` | person detection | 0.3 / 960 |

---

## 7. Config file

`config/heatguard.toml` (not in git; copy of `config/heatguard.example.toml`).
Missing keys = default · unknown keys = error · command-line flags win.

| Section | Key | Meaning | Default |
|---|---|---|---|
| `[[cameras]]` | `camera_id` · `source` · `name` · `width`/`height` | one block per camera; source = index / file / `rtsp://` | `cam-0`, `0` |
| `[analysis]` | `rate_hz` | analyses per second per camera | 6.0 |
| | `every_frame` | video files at video time | false |
| | `sensor_poll_s` | sensor read interval | 1.0 |
| | `fall_detection` | run fall model | false |
| `[person]` | `model` · `confidence` · `image_size` · `upscale_small_frames` | person detector (YOLO) | yolo11n · 0.3 · 960 · false |
| `[pose]` | `model` | MediaPipe pose model | lite |
| `[apriltag]` | `family` · `head_fraction` | tag type · search area from top of box | tag36h11 · 0.4 |
| `[fall]` | `model` · `confidence` · `fall_class_id` | fall model | … · 0.75 · 0 |
| `[identity]` | `bind_votes` · `session_gap_min` · `unknown_tags` | ID binding · new session gap · `accept`/`ignore` | 2 · 15 · accept |
| `[[identity.workers]]` | `tag_id` · `worker_id` | map a tag to a worker (e.g. spare tag) | — |
| `[workload.thresholds]` | `light_moderate` · `moderate_heavy` | level boundaries (body heights/s) | 0.08 · 0.20 |
| `[workload.motion]` | `body_weight` | whole-body vs. limb motion | 0.2 |
| `[work_time]` | `max_credit_gap_s` | longest gap still counted | 1.0 |
| `[skin_temp]` | `source` | `none` → N/A · `dummy` → DUMMY | none |
| | `dummy_solo_baseline_c` | dummy only: compare 1 worker with this | — |
| `[wbgt]` | `source` | `none` / `dummy` | none |
| `[scoring.*]` | `policy` · `params` | layer score rule (provisional) | see example |
| `[fusion]` | `policy` · `weights` | risk = Σ weight × score; any N/A → N/A | 0.25 each |
| `[overlay]` | names from [§5](#5-hotkeys) · `lang` | what the video shows at start | see §5 · en |
| `[output]` | `record` · `csv` | output files | off |

`.env` paths:

| Variable | Meaning | Default |
|---|---|---|
| `HEATGUARD_MODELS_DIR` | model folder | `models` |
| `HEATGUARD_CONFIG` | config file | `config/heatguard.toml` |
| `HEATGUARD_OUTPUT_DIR` | recordings, CSV, tags | `var/output` |

---

## 8. Automated tests

| Command | Checks |
|---|---|
| `uv run pytest` | all unit tests (model tests skipped if models missing) |
| `uv run pytest libs/heatguard-risk` | one package only |
| `uv run ruff check .` | lint |
| `uv run ruff format --check .` | formatting |

---

## 9. Troubleshooting

| Symptom | Fix |
|---|---|
| `model not found` | `uv run python scripts/fetch_models.py`; fall weights: copy into `models/` |
| `fetch_models` SSL error | run again (retries built in) |
| `config error: unknown key` | typo in `heatguard.toml`; compare with the example |
| No `W-00N` label | tag printed at 100 %? white border? facing camera? back tag → `head_fraction = 0.7` |
| `Too slow` in HUD | lower `--rate`, fewer cameras, smaller resolution, no `--fall` |
| Risk / `SK` / `WB` = `N/A` | expected without hardware; use `--dummy-sensors` for demos |
| Webcam not opening | `mvp/list_cameras.py` to see working indices; close other apps using the camera |
| `blank frame` in camera list | virtual camera (Iriun, OBS …) or covered lens; not a real feed |
| `cv2` import error | `opencv-python` got installed → `uv sync` again |
