#!/usr/bin/env bash
# Python/Cython back end: the commands of BACKEND-TASK section 4 (one JSON object on the last stdout line).
#   ./run.sh loop-build MODEL PREC | loop-run MODEL BOOK WORKERS PREC OUT | gpu-build MODEL PREC
#   ./run.sh gpu-run MODEL BOOK PREC OUT | gpu-check-cpu MODEL PREC | gpu-routes
# The tool chain is the venv made by setup.sh (.venv beside this file).
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="$HERE/.venv/bin/python"
[ -x "$PY" ] || { echo "{\"platform\": \"python\", \"command\": \"${1:-}\", \"ok\": false, \"error\": \"run setup.sh first (no .venv)\"}"; exit 1; }
exec "$PY" "$HERE/backend.py" "$@"
