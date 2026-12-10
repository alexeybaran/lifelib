#!/usr/bin/env bash
# The JAX back end behind the common commands (backends/BACKEND-TASK.md section 4). One JSON object on the last
# line of stdout; everything else on stderr. Python: PILOT_PYTHON, else this folder's .venv (setup.sh), else python3.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PILOT_PYTHON:-}"
[ -z "$PY" ] && [ -x "$HERE/.venv/bin/python" ] && PY="$HERE/.venv/bin/python"
cd "$HERE"
exec "${PY:-python3}" "$HERE/jaxrun.py" "$@"
