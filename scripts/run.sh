#!/usr/bin/env bash
# Run the demo pipeline end-to-end (Linux/Colab).
set -euo pipefail
cd "$(dirname "$0")/.."
PY="./.venv/bin/python"
JOB="${1:-demo001}"

"$PY" -m app doctor
"$PY" -m app generate --config examples/demo.yaml --job-id "$JOB"
"$PY" -m app verify --job-id "$JOB"
echo "Final video: runs/$JOB/artifacts/final_video.mp4"
