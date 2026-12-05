#!/usr/bin/env bash

set -Eeuo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$PROJECT_ROOT/."env
VENV_BIN="$PROJECT_ROOT/.venv/bin"
# On Windows (Git Bash) the venv keeps its executables in Scripts/ instead of bin/.
[[ -d "$VENV_BIN" ]] || VENV_BIN="$PROJECT_ROOT/.venv/Scripts"
PYTHON_BIN="$VENV_BIN/python"
UVICORN_BIN="$VENV_BIN/uvicorn"
VITE_BIN="$PROJECT_ROOT/apps/web/node_modules/.bin/vite"

API_PID=""
WEB_PID=""
WORKER_PID=""
WORKLOAD_PID=""
WORKLOAD_MODEL_DIR=""
WORKLOAD_DETECTOR_MODEL=""
WORKLOAD_POSE_MODEL=""
PUBLISHER_PID=""
DEMO_VIDEO=""
DEMO_SCENARIO=""
DEMO_HEAT=""
DEMO_TEMP=""
DEMO_HUMIDITY=""
DEMO_ACTIVE=false
VIDEO_STACK=true
WORKLOAD_ACTIVE=false
STARTED_MEDIAMTX=false

fail() {
  echo "error: $*" >&2
  exit 1
}

cleanup() {
  status=$?
  trap - EXIT INT TERM

  for pid in "$PUBLISHER_PID" "$WORKLOAD_PID" "$WORKER_PID" "$WEB_PID" "$API_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -TERM "$pid" 2>/dev/null || true
    fi
  done
  for pid in "$PUBLISHER_PID" "$WORKLOAD_PID" "$WORKER_PID" "$WEB_PID" "$API_PID"; do
    if [[ -n "$pid" ]]; then
      wait "$pid" 2>/dev/null || true
    fi
  done

  if [[ -n "$WORKLOAD_MODEL_DIR" ]]; then
    rm -f -- "$WORKLOAD_MODEL_DIR/yolo11n.pt" "$WORKLOAD_MODEL_DIR/pose_landmarker_lite.task"
    rmdir -- "$WORKLOAD_MODEL_DIR" || true
  fi

  if [[ "$STARTED_MEDIAMTX" == true ]]; then
    docker compose --project-directory "$PROJECT_ROOT" stop mediamtx >/dev/null || true
  fi

  exit "$status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

wait_for_url() {
  name=$1
  url=$2
  pid=$3

  for _ in {1..40}; do
    if curl --fail --silent --show-error "$url" >/dev/null 2>&1; then
      return 0
    fi
    if ! kill -0 "$pid" 2>/dev/null; then
      wait "$pid" || true
      fail "$name exited during startup"
    fi
    sleep 0.25
  done

  fail "$name did not become ready at $url"
}

assert_port_free() {
  port=$1
  if command -v ss >/dev/null 2>&1; then
    if [[ -n "$(ss -tlnH "sport = :$port" 2>/dev/null)" ]]; then
      ss -tlpn "sport = :$port" >&2 || true
      fail "port $port is already in use; stop or reuse its owner"
    fi
  elif command -v lsof >/dev/null 2>&1; then
    if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
      lsof -nP -iTCP:"$port" -sTCP:LISTEN >&2
      fail "port $port is already in use; stop or reuse its owner"
    fi
  elif command -v fuser >/dev/null 2>&1; then
    if fuser "$port/tcp" >/dev/null 2>&1; then
      fuser -v "$port/tcp" >&2 || true
      fail "port $port is already in use; stop or reuse its owner"
    fi
  elif [[ -x "$PYTHON_BIN" ]]; then
    if ! "$PYTHON_BIN" -c "import socket; s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(('0.0.0.0', $port)); s.close()" >/dev/null 2>&1; then
      fail "port $port is already in use; stop or reuse its owner"
    fi
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --simulate)
      [[ $# -ge 2 && -n "$2" ]] || fail "--simulate requires indoor or outdoor"
      DEMO_SCENARIO="$2"
      shift 2
      ;;
    --demo-video)
      [[ $# -ge 2 && -n "$2" ]] || fail "--demo-video requires a video file path"
      DEMO_VIDEO="$2"
      shift 2
      ;;
    --demo-heat|--demo-temp|--demo-humidity)
      [[ $# -ge 2 && -n "$2" ]] || fail "$1 requires a value"
      case "$1" in
        --demo-heat) DEMO_HEAT="$2" ;;
        --demo-temp) DEMO_TEMP="$2" ;;
        --demo-humidity) DEMO_HUMIDITY="$2" ;;
      esac
      shift 2
      ;;
    -h|--help)
      echo "Usage: $0 [--demo-video /path/to/video.mp4] [--demo-heat caution|high|unknown]"
      echo "Simulation: $0 --simulate indoor|outdoor [--demo-video /path/to/video.mp4]"
      echo "Simulates environment and infrared data. Video replay also runs both camera workers."
      echo "Heat options: --demo-temp Celsius (-40..60), --demo-humidity percent (0..100)"
      echo "Heat defaults: 30 Celsius, 60 percent; temperature/humidity require --demo-heat."
      echo "Demo example: $0 --demo-video \"\$HOME/Downloads/video.mp4\""
      echo "Demo footage loops in real time; events use var/demo and notifications are disabled."
      exit 0
      ;;
    *) fail "unknown argument: $1 (use --help)" ;;
  esac
done

if [[ -n "$DEMO_SCENARIO" && "$DEMO_SCENARIO" != indoor && "$DEMO_SCENARIO" != outdoor ]]; then
  fail "--simulate requires indoor or outdoor"
fi
if [[ -n "$DEMO_SCENARIO" && -n "$DEMO_HEAT" ]]; then
  fail "--simulate and --demo-heat are mutually exclusive"
fi

if [[ -n "$DEMO_HEAT" && "$DEMO_HEAT" != caution && "$DEMO_HEAT" != high && "$DEMO_HEAT" != unknown ]]; then
  fail "--demo-heat must be caution, high, or unknown"
fi
if [[ -z "$DEMO_HEAT" && ( -n "$DEMO_TEMP" || -n "$DEMO_HUMIDITY" ) ]]; then
  fail "--demo-temp and --demo-humidity require --demo-heat"
fi
if [[ -n "$DEMO_HEAT" ]]; then
  "$PYTHON_BIN" - "${DEMO_TEMP:-30}" "${DEMO_HUMIDITY:-60}" <<'PY' || exit 1
import math
import sys

try:
    temperature, humidity = map(float, sys.argv[1:])
    if not (math.isfinite(temperature) and -40 <= temperature <= 60
            and math.isfinite(humidity) and 0 <= humidity <= 100):
        raise ValueError
except ValueError:
    raise SystemExit("error: invalid demo temperature (-40..60) or humidity (0..100)")
PY
fi

if [[ -n "$DEMO_VIDEO" ]]; then
  DEMO_VIDEO="${DEMO_VIDEO/#\~\//$HOME/}"
  [[ -f "$DEMO_VIDEO" && -r "$DEMO_VIDEO" ]] || fail "demo video not found or unreadable: $DEMO_VIDEO"
  for command_name in ffmpeg ffprobe; do
    command -v "$command_name" >/dev/null || fail "required command not found: $command_name"
  done
  if ! video_codec="$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name \
    -of default=noprint_wrappers=1:nokey=1 "$DEMO_VIDEO")" || [[ -z "$video_codec" ]]; then
    fail "demo file does not contain a readable video stream"
  fi
fi

[[ -f "$ENV_FILE" ]] || fail "missing local environment file; copy the supplied example"

set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

is_enabled() {
  [[ "${1:-false}" =~ ^([Tt][Rr][Uu][Ee]|1|[Yy][Ee][Ss]|[Oo][Nn])$ ]]
}

if [[ -z "$DEMO_SCENARIO" ]] && is_enabled "${HEAT_SIMULATION:-}"; then
  DEMO_SCENARIO="${SITE_ENVIRONMENT:-indoor}"
fi
if [[ -n "$DEMO_SCENARIO" ]]; then
  if [[ "$DEMO_SCENARIO" != indoor && "$DEMO_SCENARIO" != outdoor ]]; then
    fail "hardware simulation requires SITE_ENVIRONMENT=indoor or outdoor"
  fi
  if [[ -n "$DEMO_HEAT" ]] || is_enabled "${HEAT_EMULATE:-}"; then
    fail "hardware simulation and forced heat demo are mutually exclusive"
  fi
  export HEAT_SIMULATION=true SITE_ENVIRONMENT="$DEMO_SCENARIO"
  if [[ -n "$DEMO_VIDEO" ]]; then
    export WORKLOAD_CAMERA_ENABLED=true
  else
    VIDEO_STACK=false
    export WORKLOAD_CAMERA_ENABLED=false CAMERA_PATH=simulation-no-camera
  fi
fi

if [[ -n "$DEMO_HEAT" ]]; then
  export HEAT_EMULATE=true HEAT_DEMO_RISK="$DEMO_HEAT"
  export HEAT_DEMO_TEMPERATURE_C="${DEMO_TEMP:-30}" HEAT_DEMO_HUMIDITY_PERCENT="${DEMO_HUMIDITY:-60}"
fi
HEAT_EMULATE="${HEAT_EMULATE:-false}"
if [[ -n "$DEMO_VIDEO" || -n "$DEMO_SCENARIO" ]] || is_enabled "$HEAT_EMULATE"; then
  DEMO_ACTIVE=true
  export DEMO_MODE=true
fi

HEATGUARD_MODELS_DIR="${HEATGUARD_MODELS_DIR:-$PROJECT_ROOT/models}"
if [[ "$HEATGUARD_MODELS_DIR" != /* ]]; then
  HEATGUARD_MODELS_DIR="$PROJECT_ROOT/$HEATGUARD_MODELS_DIR"
fi

FALL_MODEL_PATH="${FALL_MODEL_PATH:-}"
if [[ -z "$FALL_MODEL_PATH" ]]; then
  if [[ -f "$HEATGUARD_MODELS_DIR/fall_detection_best.pt" ]]; then
    FALL_MODEL_PATH="$HEATGUARD_MODELS_DIR/fall_detection_best.pt"
  elif [[ -f "$HEATGUARD_MODELS_DIR/mixed_100_epoch_09072026.pt" ]]; then
    FALL_MODEL_PATH="$HEATGUARD_MODELS_DIR/mixed_100_epoch_09072026.pt"
  elif [[ -f "$PROJECT_ROOT/assets/fall_detection_best.pt" ]]; then
    FALL_MODEL_PATH="$PROJECT_ROOT/assets/fall_detection_best.pt"
  else
    FALL_MODEL_PATH="$HOME/Downloads/source_code/weights/fall_detection_best.pt"
  fi
fi
FALL_CLASS_ID="${FALL_CLASS_ID:-0}"
CAMERA_PATH="${CAMERA_PATH:-camera-01}"
DATA_DIR="${DATA_DIR:-$PROJECT_ROOT/var}"
if [[ "$DEMO_ACTIVE" == true ]]; then
  export DATA_DIR="$PROJECT_ROOT/var/demo"
  export SITE_ID=demo-video
  if [[ -n "$DEMO_SCENARIO" ]]; then
    export DATA_DIR="$DATA_DIR/$DEMO_SCENARIO" SITE_ID="demo-$DEMO_SCENARIO"
  elif is_enabled "$HEAT_EMULATE"; then
    export SITE_ID=demo-heat
  fi
fi
if [[ "$DATA_DIR" != /* ]]; then
  DATA_DIR="$PROJECT_ROOT/$DATA_DIR"
fi
export DATA_DIR

if [[ "$FALL_MODEL_PATH" != /* ]]; then
  FALL_MODEL_PATH="$PROJECT_ROOT/$FALL_MODEL_PATH"
fi

if [[ "$VIDEO_STACK" == true ]]; then
  [[ -f "$FALL_MODEL_PATH" ]] || fail "fall model file not found"
  if is_enabled "${WORKLOAD_CAMERA_ENABLED:-}" && ! is_enabled "$HEAT_EMULATE"; then
    WORKLOAD_ACTIVE=true
  fi
fi
[[ -x "$PYTHON_BIN" ]] || fail "missing project virtual environment; run uv sync --group dev"
[[ -x "$UVICORN_BIN" ]] || fail "uvicorn is not installed in the project virtual environment"
[[ -x "$VITE_BIN" ]] || fail "web dependencies are missing; run pnpm install in apps/web"

command -v curl >/dev/null || fail "required command not found: curl"

assert_port_free 8000
assert_port_free 5173

if [[ "$WORKLOAD_ACTIVE" == true ]]; then
  "$PYTHON_BIN" -c 'import cv2, mediapipe, ultralytics' || fail "run uv sync --group dev"
  if [[ -f "$HEATGUARD_MODELS_DIR/yolo11n.pt" && -f "$HEATGUARD_MODELS_DIR/pose_landmarker_lite.task" ]]; then
    WORKLOAD_DETECTOR_MODEL="$HEATGUARD_MODELS_DIR/yolo11n.pt"
    WORKLOAD_POSE_MODEL="$HEATGUARD_MODELS_DIR/pose_landmarker_lite.task"
  elif [[ -f "$PROJECT_ROOT/work_intensity.zip" ]]; then
    command -v unzip >/dev/null || fail "required command not found: unzip"
    mkdir -p "$DATA_DIR"
    WORKLOAD_MODEL_DIR="$(mktemp -d "$DATA_DIR/work-intensity-models.XXXXXX")"
    unzip -jq "$PROJECT_ROOT/work_intensity.zip" yolo11n.pt pose_landmarker_lite.task \
      -d "$WORKLOAD_MODEL_DIR" || fail "could not extract workload checkpoints from work_intensity.zip"
    WORKLOAD_DETECTOR_MODEL="$WORKLOAD_MODEL_DIR/yolo11n.pt"
    WORKLOAD_POSE_MODEL="$WORKLOAD_MODEL_DIR/pose_landmarker_lite.task"
  else
    fail "workload models not found in $HEATGUARD_MODELS_DIR; run 'uv run python scripts/fetch_models.py'"
  fi
fi

if [[ "$VIDEO_STACK" == true ]] && ! {
  [[ -n "$DEMO_SCENARIO" ]] &&
    curl --fail --silent --max-time 2 http://127.0.0.1:9997/v3/paths/list >/dev/null
}; then
  command -v docker >/dev/null || fail "required command not found: docker"
  if ! docker_err="$(docker info 2>&1 >/dev/null)"; then
    if [[ "$docker_err" == *"permission denied"* ]]; then
      fail "Docker permission denied. Ensure your user is in the docker group:
    sudo usermod -aG docker \$USER
Then log in again or run 'newgrp docker'."
    elif [[ "$(uname -s)" == "Darwin" ]]; then
      fail "Docker is unavailable; start OrbStack or Docker Desktop"
    else
      fail "Docker is unavailable; start the Docker daemon (e.g. 'sudo systemctl start docker')"
    fi
  fi

  if ! docker compose --project-directory "$PROJECT_ROOT" ps --status running --services \
    | grep -qx mediamtx; then
    docker compose --project-directory "$PROJECT_ROOT" up -d mediamtx
    STARTED_MEDIAMTX=true
  fi
fi

if [[ -n "$DEMO_VIDEO" ]]; then
  wait_for_url "MediaMTX" "http://127.0.0.1:9997/v3/paths/list" "$$"
  if ! CAMERA_PATH="$CAMERA_PATH" "$PYTHON_BIN" - <<'PY'
import json
import os
from urllib.request import urlopen

with urlopen("http://127.0.0.1:9997/v3/paths/list", timeout=5) as response:
    paths = json.load(response)["items"]
if any(path["name"] == os.environ["CAMERA_PATH"] and path["online"] for path in paths):
    raise SystemExit(1)
PY
  then
    fail "camera path is already publishing or could not be checked; disconnect it before running a demo"
  fi
  echo "DEMO: $DEMO_VIDEO (looping); site: $SITE_ID; data: $DATA_DIR"
fi
if [[ "$DEMO_ACTIVE" == true ]]; then
  echo "DEMO: site $SITE_ID; data $DATA_DIR; external notifications are disabled."
  if [[ -n "$DEMO_HEAT" ]]; then
    echo "SIMULATED heat: $DEMO_HEAT; ${DEMO_TEMP:-30} Celsius; ${DEMO_HUMIDITY:-60}% humidity."
  fi
fi

# Bind all interfaces so LAN devices (e.g. the ESP32-S3 env sensor) can POST telemetry.
if [[ "$DEMO_ACTIVE" == true ]]; then
  PYTHONPATH="$PROJECT_ROOT/apps/api/src" "$PYTHON_BIN" - <<'PY' &
import uvicorn
from wbgt_pilot.app import create_app
from wbgt_pilot.settings import Settings

settings = Settings(ntfy_endpoint=None, ntfy_token=None).for_runtime()
uvicorn.run(
    create_app(settings=settings),
    host="127.0.0.1" if settings.heat_simulation else "0.0.0.0",
)
PY
else
  "$UVICORN_BIN" wbgt_pilot.app:app --app-dir "$PROJECT_ROOT/apps/api/src" --host 0.0.0.0 &
fi
API_PID=$!
wait_for_url "FastAPI" "http://127.0.0.1:8000/health" "$API_PID"

(
  cd "$PROJECT_ROOT/apps/web"
  exec "$VITE_BIN"
) &
WEB_PID=$!
wait_for_url "Vite" "http://localhost:5173/" "$WEB_PID"

echo "Development stack ready: http://localhost:5173"
if [[ "$VIDEO_STACK" == true ]]; then
  echo "Fall detection worker starting; press Ctrl+C to stop this stack."
  READER_URL="rtsp://${MTX_READER_USER}:${MTX_READER_PASSWORD}@127.0.0.1:8554/${CAMERA_PATH}"
  PYTHONPATH="$PROJECT_ROOT/apps/api/src:$PROJECT_ROOT/apps/worker" \
    "$PYTHON_BIN" "$PROJECT_ROOT/apps/worker/run_fall_worker.py" \
    --model "$FALL_MODEL_PATH" \
    --fall-class-id "$FALL_CLASS_ID" \
    --data-dir "$DATA_DIR" \
    --camera "$CAMERA_PATH" \
    --stream-url "$READER_URL" &
  WORKER_PID=$!

  if [[ "$WORKLOAD_ACTIVE" == true ]]; then
    PYTHONPATH="$PROJECT_ROOT/apps/api/src:$PROJECT_ROOT/apps/worker" \
      "$PYTHON_BIN" "$PROJECT_ROOT/apps/worker/run_workload_worker.py" \
      --detector-model "$WORKLOAD_DETECTOR_MODEL" \
      --pose-model "$WORKLOAD_POSE_MODEL" \
      --data-dir "$DATA_DIR" \
      --camera "$CAMERA_PATH" \
      --stream-url "$READER_URL" &
    WORKLOAD_PID=$!
  fi
  unset READER_URL
fi

if [[ -n "$DEMO_VIDEO" ]]; then
  PUBLISH_URL="$(CAMERA_PATH="$CAMERA_PATH" "$PYTHON_BIN" - <<'PY'
import os
from urllib.parse import quote

user = quote(os.environ["MTX_PUBLISH_USER"], safe="")
password = quote(os.environ["MTX_PUBLISH_PASSWORD"], safe="")
path = quote(os.environ["CAMERA_PATH"], safe="/")
print(f"rtsp://{user}:{password}@127.0.0.1:8554/{path}")
PY
  )"
  ffmpeg -nostdin -hide_banner -loglevel error \
    -re -stream_loop -1 -i "$DEMO_VIDEO" -map 0:v:0 -an \
    -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" \
    -c:v libx264 -preset ultrafast -tune zerolatency \
    -profile:v baseline -pix_fmt yuv420p -bf 0 -g 10 \
    -f rtsp -rtsp_transport tcp "$PUBLISH_URL" &
  PUBLISHER_PID=$!
  unset PUBLISH_URL
fi

if [[ "$DEMO_ACTIVE" == true ]]; then
  while true; do
    if [[ -n "$WORKLOAD_PID" ]] && ! kill -0 "$WORKLOAD_PID" 2>/dev/null; then
      wait "$WORKLOAD_PID" || true
      echo "warning: workload worker stopped; using fallback workload" >&2
      WORKLOAD_PID=""
    fi
    for pid in "$PUBLISHER_PID" "$WORKER_PID" "$WEB_PID" "$API_PID"; do
      [[ -n "$pid" ]] || continue
      if ! kill -0 "$pid" 2>/dev/null; then
        wait "$pid" || fail "a demo process failed; stopping the stack"
        fail "a demo process exited unexpectedly; stopping the stack"
      fi
    done
    sleep 1
  done
else
  wait "$WORKER_PID"
fi
