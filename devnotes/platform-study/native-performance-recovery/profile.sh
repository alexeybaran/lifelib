#!/usr/bin/env bash
# Diagnostics remain outside the paired acceptance runs.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
study=$(dirname "$here")
home=${POC5_HOME:?set by replay.sh}
mkdir -p "$home/profile"
exec 9> "$home/benchmark.lock"
flock -x 9
products=()
languages=()
modes=()
while (($#)); do
    case "$1" in
        --product) products+=(--model "$2"); shift 2 ;;
        --language) languages+=("$2"); shift 2 ;;
        --mode) modes+=("$2"); shift 2 ;;
        *) echo "Unknown diagnostic option $1" >&2; exit 64 ;;
    esac
done
if ((${#languages[@]} == 0)); then languages=(cs jl); fi
if ((${#modes[@]} == 0)); then modes=(cpu recursive); fi
status=0
cores=$(python -c 'import os;print(",".join(map(str,sorted(os.sched_getaffinity(0))[:4])))')
export STUDY_DOTNET=$(command -v dotnet) STUDY_JULIA=$(command -v julia)
cd "$study/native-study"
for language in "${languages[@]}"; do
    case $language in
        cs)
            dotnet build cs/NativeStudy.csproj -c Release --disable-build-servers > "$home/profile/native-build-cs.log" 2>&1 || status=1
            pilot=cs; bridge=cs-roslyn
            ;;
        jl) pilot=julia; bridge=julia-memory ;;
    esac
    for mode in "${modes[@]}"; do
        output=$(mktemp -d "$home/profile/$language-$mode.XXXXXXXX")
        args=()
        if [[ $mode == cpu ]]; then
            args=(--book 256 --workers 1 --reps 3 --pilot "$pilot" --pilot "$bridge")
        else
            args=(--book timing --workers 1 --workers 4 --reps 3 --mode native-recursive --platform "$pilot")
        fi
        taskset -c "$cores" python bench_loops.py "${products[@]}" "${args[@]}" --out "$output" > "$output/run.log" 2>&1 || status=1
        python - "$output/runs.jsonl" <<'PY' || status=1
import json
from pathlib import Path
import sys

rows = [json.loads(row) for row in Path(sys.argv[1]).read_text().splitlines()]
if not rows or any("error" in row for row in rows):
    sys.exit(1)
PY
    done
done
exit "$status"
