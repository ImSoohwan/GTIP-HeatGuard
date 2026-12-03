# HeatGuard — CV side

Heat-stroke early warning for outdoor workers (G-TIP 2026). This repository holds the
computer-vision side: worker identification with AprilTags, the pre-detection risk layers, and a
single composited demo video. It is built to be merged into
[`gtip-2026-wbgt`](https://github.com/alaireselene/gtip-2026-wbgt) (same tooling and style).

> Status: **work in progress** (W1-04). See [`docs/MIGRATION_PLAN.md`](docs/MIGRATION_PLAN.md)
> for the design and the phase plan.

## Layout

```
libs/
  heatguard-core/      shared types, config, clock (numpy only)
  heatguard-vision/    camera, person tracking, pose, AprilTag, worker identity
  heatguard-risk/      the 4 pre-detection layers + scoring policies + fusion
    layers/workload    (1) work intensity (MediaPipe pose -> Light/Moderate/Heavy)
    layers/work_time   (2) accumulated work time per worker
    layers/skin_temp   (3) skin-temperature deviation (dummy for now)
    layers/wbgt        (4) WBGT (dummy for now)
  heatguard-viz/       overlays composited into one video, each one toggleable
  heatguard-pipeline/  wiring of the above into one system
mvp/                   standalone demos per feature (OpenCV windows live only here)
```

Dependency rules: `libs` never import `mvp` or `apps`; `heatguard-core` has no heavy
dependencies; `heatguard-risk` does not import `heatguard-vision`.

## Requirements

- Python **3.12** and [uv](https://docs.astral.sh/uv/)
- Windows, macOS or Linux; CPU only (no GPU needed)

## Setup

```bash
# install uv (any one of these)
pip install uv
# or: https://docs.astral.sh/uv/getting-started/installation/

uv python install 3.12
uv sync
cp .env.example .env
```

Notes:
- `opencv-python` is deliberately disabled in `pyproject.toml`; `opencv-contrib-python` provides
  `cv2` (including `cv2.aruco`). Never install both.
- Pinned to match the main repo: `numpy<2`, `torch==2.2.2` (CPU), `mediapipe==0.10.14`,
  `protobuf==4.25.3`.

## Checks

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## Data attribution

The fall-detection model was trained on Roboflow Universe datasets (CC BY 4.0):
- heartbroker. *Fall Down Dataset*. https://universe.roboflow.com/heartbroker/fall-down-boaou
- Jucy. *fall down Dataset*. https://universe.roboflow.com/jucy-yz4re/fall-down-70epg
- white. *fall down Dataset*. https://universe.roboflow.com/white-ix4zv/fall-down-itrei
