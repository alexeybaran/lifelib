#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel)
study=$(dirname "$here")
trial="$study/end-to-end-trial"
mode=${1:-all}
if (($#)); then shift; fi
out=${POC5_HOME:-}
phase=confirmation
resume=()
filters=()
bench_filters=()
while (($#)); do
    case "$1" in
        --out) out=${2:?missing output directory}; shift 2 ;;
        --language|--product|--mode) filters+=("$1" "${2:?missing filter}"); shift 2 ;;
        --variant|--workers) bench_filters+=("$1" "${2:?missing filter}"); shift 2 ;;
        --phase) phase=${2:?missing benchmark phase}; shift 2 ;;
        --resume) resume=(--resume); shift ;;
        *) echo "Unknown replay option $1" >&2; exit 64 ;;
    esac
done
if [[ -z $out ]]; then out=$(mktemp -d "${POC5_SCRATCH:-$root}/poc5-run.XXXXXXXX"); fi
mkdir -p "$out/receipts"
export POC5_HOME=$(realpath "$out")
export POC5_BOOKS="$POC5_HOME/books" POC4_BOOKS="$POC5_HOME/books" POC4_GOLD="$POC5_HOME/gold"
export POC5_OUT="$POC5_HOME/candidates" POC4_OUT="$POC5_HOME/poc4"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1 DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
export DOTNET_CLI_HOME=${DOTNET_CLI_HOME:-$POC5_HOME/dotnet-home}
export NUGET_PACKAGES=${NUGET_PACKAGES:-$POC5_HOME/nuget}
export JULIA_DEPOT_PATH=${JULIA_DEPOT_PATH:-$POC5_HOME/julia-depot:}
export TMPDIR="$POC5_HOME/tmp"
mkdir -p "$TMPDIR"
echo "PoC 5 receipts in $POC5_HOME" >&2

preflight() {
    (
        cd "$trial"
        source "$here/pins.env"
        git merge-base --is-ancestor "$P4" HEAD
        for revision in "$P4" "$P3" "$LOOP" "$ARCHIVE"; do
            git rev-parse --verify "$revision^{commit}"
        done
        test "$(git rev-parse "$ARCHIVE:devnotes/platform-study/gpu-pilot/backends/results-laptop/results-full.json")" = "$ARCHIVED_RESULTS"
        git ls-tree "$P4" ../round2/{va,myga,unseen}-inputs ../authoring-trial/manifest.json | diff -u inputs.lock -
        git diff --exit-code "$P4" -- ../round2/{va,myga,unseen}-inputs ../authoring-trial/manifest.json .
        python eval/audit.py > "$POC5_HOME/receipts/p4-audit.jsonl"
        python historical.py | diff -u evidence/history.jsonl -
        bash replay.sh summarize > "$POC5_HOME/receipts/p4-summary.log"
        if [[ -n ${KIT:-} ]]; then
            test "$(git -C "$KIT" rev-parse HEAD)" = "$KIT_REVISION"
        fi
        uname -sm
        taskset -pc $$
        cat /sys/fs/cgroup/{cpu.max,cpuset.cpus.effective,memory.max}
        for tool in bash git jq patch taskset strace bwrap; do command -v "$tool"; done
        g++ -dumpfullversion
        python --version
        python -m pip freeze
        dotnet --info
        julia --version
    ) | tee "$POC5_HOME/receipts/preflight.log"
}

reference() { python "$here/eval/verify.py" reference --out "$POC5_HOME" "${resume[@]}"; }
controls() { python "$here/controls.py" --out "$POC5_HOME" "${filters[@]}"; }
verify() { python "$here/eval/verify.py" verify --out "$POC5_HOME" "${filters[@]}" "${resume[@]}" | tee "$POC5_HOME/receipts/verify.$(date -u +%s%N).jsonl"; }
profile() { bash "$here/profile.sh" "${filters[@]}"; }
bench() { python "$here/bench.py" run --out "$POC5_HOME" --phase "$phase" "${filters[@]}" "${bench_filters[@]}" "${resume[@]}"; }
summarize() { python "$here/bench.py" summarize --out "$POC5_HOME" --phase "$phase" "${filters[@]}" "${bench_filters[@]}"; }
fast() {
    local index failure=0
    local -a languages=() modes=() languages_for_eval=()
    for ((index=0; index<${#filters[@]}; index+=2)); do
        case ${filters[index]} in
            --language) languages+=("${filters[index+1]}"); languages_for_eval+=(--language "${filters[index+1]}") ;;
            --mode) modes+=("${filters[index+1]}") ;;
            --product) [[ ${filters[index+1]} == va ]] || { echo 'Fast generation currently covers VA' >&2; return 64; } ;;
        esac
    done
    if ((${#languages[@]} == 0)); then languages=(cs jl); fi
    if ((${#modes[@]} == 0)); then modes=(cpu recursive); fi
    reference || return
    for run_mode in "${modes[@]}"; do
        if [[ $run_mode == cpu ]]; then
            PYTHONPATH="$here${PYTHONPATH:+:$PYTHONPATH}" python -c \
                'from pathlib import Path; import sys; from controls import stage_loop; stage_loop(Path(sys.argv[1]))' "$POC5_HOME" || return
            python "$here/eval/verify_fast.py" reference --out "$POC5_HOME" || return
            python "$here/eval/verify_fast.py" verify --out "$POC5_HOME" "${languages_for_eval[@]}" \
                | tee "$POC5_HOME/receipts/fast-verify.$(date -u +%s%N).jsonl" || failure=1
        else
            for language in "${languages[@]}"; do
                for revision in amount2 new1; do
                    python "$here/fast/recursive/replay.py" --language "$language" --revision "$revision" --out "$POC5_HOME" || failure=1
                done
            done
        fi
    done
    return "$failure"
}

case "$mode" in
    preflight|reference|controls|verify|profile|bench|summarize|fast) "$mode" ;;
    all)
        failure=0
        for step in preflight reference controls verify profile bench summarize; do
            ("$step") || { echo "PoC 5 step incomplete: $step" >&2; failure=1; }
        done
        exit "$failure"
        ;;
    *) echo "Usage: $0 fast|preflight|reference|controls|verify|profile|bench|summarize|all [--out DIR] [--language cs|jl] [--product va|myga|ulsg] [--mode recursive|cpu] [--phase screening|confirmation] [--variant base|amount2] [--workers 1|4] [--resume]" >&2; exit 64 ;;
esac
