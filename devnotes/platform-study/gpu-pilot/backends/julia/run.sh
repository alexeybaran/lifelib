#!/usr/bin/env bash
# Julia back end: the common commands of backends/BACKEND-TASK.md section 4 (one JSON object on the last
# stdout line). loop-run starts Julia with WORKERS threads.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
JULIA="$HERE/.toolchain/julia-1.13.4/bin/julia"
export JULIA_DEPOT_PATH="$HERE/.depot"
export JULIA_PKG_PRECOMPILE_AUTO=0
CMD=${1:-}
if [ ! -x "$JULIA" ]; then
    printf '{"platform": "julia", "command": "%s", "model": "%s", "ok": false, "error": "Julia not installed: run backends/julia/setup.sh"}\n' "$CMD" "${2:-}"
    exit 0
fi
THREADS=1
[ "$CMD" = loop-run ] && THREADS=${4:-1}
exec "$JULIA" -t "$THREADS" -O3 --project="$HERE" "$HERE/src/cli.jl" "$@"
