#!/usr/bin/env bash
# One-shot, repeatable installer (Linux/Colab). Safe to re-run. SPEC.md s.5.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== AI Character Video Pipeline installer =="

# 1) venv
if [ ! -d ".venv" ]; then python3 -m venv .venv; fi
PY="./.venv/bin/python"
"$PY" -m pip install -q -U pip
"$PY" -m pip install -q -r requirements.txt
echo "Python deps installed."

# 2) ffmpeg (use system if present; else note)
if command -v ffmpeg >/dev/null 2>&1; then
  echo "ffmpeg found: $(command -v ffmpeg)"
else
  echo "ffmpeg not found. Install via your package manager (apt-get install -y ffmpeg) or conda."
fi

# 3) Blender check
if [ -n "${BLENDER:-}" ] && [ -x "${BLENDER}" ]; then
  echo "Blender: ${BLENDER}"
elif command -v blender >/dev/null 2>&1; then
  echo "Blender: $(command -v blender)"
else
  echo "Blender NOT found. Install Blender 4.5 LTS and set \$BLENDER (or apt-get install blender)."
fi

echo "Done. Next: ./.venv/bin/python -m app doctor && bash scripts/run.sh"
