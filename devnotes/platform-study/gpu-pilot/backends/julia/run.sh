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
# One logical CPU per physical core (bulletin idea 9): with SMT and W <= physical cores, start Julia under taskset on
# the first logical CPU of W distinct cores (from /sys topology). No SMT, W > cores, no taskset, or PILOT_PIN=0: unchanged.
PIN=()
if [ "$CMD" = loop-run ] && [ "${PILOT_PIN:-1}" = 1 ] && command -v taskset >/dev/null 2>&1; then
    CPUS=$(for f in ${SYSCPU:-/sys/devices/system/cpu}/cpu[0-9]*/topology/thread_siblings_list; do [ -r "$f" ] && sed -e 's/[,-].*//' "$f"; done 2>/dev/null | sort -n -u)
    NCORE=$(echo "$CPUS" | grep -c .)
    NLOG=$(ls -d ${SYSCPU:-/sys/devices/system/cpu}/cpu[0-9]* 2>/dev/null | wc -l)
    if [ "$NCORE" -gt 0 ] && [ "$NLOG" -gt "$NCORE" ] && [ "$THREADS" -le "$NCORE" ] && [ "$THREADS" -gt 1 ]; then
        PIN=(taskset -c "$(echo "$CPUS" | head -n "$THREADS" | paste -sd, -)")
    fi
fi
exec "${PIN[@]}" "$JULIA" -t "$THREADS" -O3 ${PILOT_JFLAGS:-} --project="$HERE" "$HERE/src/cli.jl" "$@"
