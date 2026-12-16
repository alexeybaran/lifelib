#!/usr/bin/env bash
# Run from any directory. New receipts always live outside the tracked evidence.
set -euo pipefail
cd "$(dirname "$0")"
mode=${1:-all}
if [[ $mode == summarize ]]; then
    sha256sum --quiet -c SHA256SUMS
    python audit_runs.py
    python tables.py | diff -u RATES.md -
    python crossover.py
    exec python summarize.py "${2:-evidence}"
fi
export PATH="/workspace/dotnet:/workspace/julia/bin:$PATH"
export PYTHONPATH="/workspace/deps${PYTHONPATH:+:$PYTHONPATH}" OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
if [[ -d /workspace/julia-depot ]]; then export JULIA_DEPOT_PATH=/workspace/julia-depot:; fi
if [[ -d /workspace/dotnet ]]; then
    export DOTNET_ROOT=/workspace/dotnet DOTNET_CLI_HOME=/workspace/dotnet-home NUGET_PACKAGES=/workspace/nuget
fi
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
cuda=/workspace/julia-depot/artifacts/fa3b958ead91add96f0c6d67193b25bff9d59643/lib
if [[ -d $cuda ]]; then export PILOT_CUDA_LIBS=${PILOT_CUDA_LIBS:-$cuda}; fi
device(){ command -v nvidia-smi >/dev/null && nvidia-smi -L | grep -q '^GPU '; }
preflight(){
    date -u
    uname -sm
    lscpu | grep -E '^Model name|^Thread|^Core|^CPU\('
    cat /sys/fs/cgroup/{cpu.max,memory.max} 2>/dev/null || true
    taskset -pc $$
    python -c 'import sys,numpy,modelx,networkx; print(sys.version,numpy.__version__,modelx.__version__,networkx.__version__)'
    g++ --version | head -1
    dotnet --version
    julia --version
    command -v strace bwrap jq
    for p in dcc22906dfa85cedc9be60ef7c3618f652ecb176 0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c 9786dece10b87b5c17a573eb98f1e4895248ac88; do
        git rev-parse --verify "$p^{commit}"
    done
    git ls-tree HEAD ../round2/{va,myga,unseen}-inputs ../authoring-trial/manifest.json | diff -u inputs.lock -
    python historical.py | diff -u evidence/history.jsonl -
    if device; then nvidia-smi; else echo 'NVIDIA unmeasured'; fi
}
preflight
case "$mode" in
    preflight) exit 0;;
    gpu) if ! device; then exit 2; fi;;
    verify|cpu|all) ;;
    *) echo "usage: $0 preflight|verify|cpu|gpu|all|summarize" >&2; exit 64;;
esac
export POC4_HOME=${POC4_HOME:-$(mktemp -d "${TMPDIR:-/tmp}/poc4.XXXXXXXX")}
mkdir -p "$POC4_HOME"
POC4_HOME=$(realpath "$POC4_HOME")
h=$(realpath "$POC4_HOME")
echo "Raw files in $h"
export POC4_OUT="$h/poc4-out" POC4_BOOKS="$h/poc4-books" POC4_GOLD="$h/poc4-gold"
export POC_OUT="$POC4_OUT" POC_BOOKS="$POC4_BOOKS"
export RELEASE="$h/release.jsonl" RELEASE_CHECK="$h/release-check.jsonl" VERIFIED="$h/verified.jsonl" CHECKS="$h/checks.jsonl"
export BACK="$h/pilot/devnotes/platform-study/gpu-pilot/backends" MATCH="$h/match"
if [[ ! -e $h/ready ]]; then
    mkdir "$h/pilot"
    git -C ../../.. archive 0925d0bcbf2df6463226c3f0ef8d5129e7c94c1c devnotes/platform-study/{gpu-pilot/backends,round2} | tar -xf - -C "$h/pilot"
    (cd ../authoring-trial && python verify_archive.py && python measurements.py evidence) > "$h/archive.log"
    bash eval/replay.sh reference > "$h/reference.jsonl"
    python matched.py "$BACK" "$MATCH"
    for p in cpp dotnet; do
        for m in va myga ulsg; do bash "$BACK/$p/run.sh" loop-build "$m" f64; done
    done > "$h/build.jsonl"
    bash "$MATCH/cpp/run.sh" loop-build va f64 >> "$h/build.jsonl"
    python controls.py verify > "$CHECKS"
    bash py/replay.sh all > "$h/py.log" 2>&1
    bash cs/replay.sh > "$h/cs.log" 2>&1
    for case in new1 new2; do bash cs/change.sh "$case" >> "$h/cs.log" 2>&1; done
    bash cs/probes.sh > "$h/cs-probes.log" 2>&1
    CS_ISOLATE=1 POC4_OUT="$h/isolated-cs" bash cs/replay.sh amount2 > "$h/cs-isolated.log" 2>&1
    bash jl/replay.sh diagnostics > "$h/jl-probes.log" 2>&1
    bash julia-isolated.sh > "$h/jl-isolated.log" 2>&1
    bash jl/replay.sh > "$h/jl.log" 2>&1
    bash eval/replay.sh review > "$h/review.log"
    python eval/check.py > "$VERIFIED"
    python eval/check.py new1-2 new2-2 > "$h/changes.jsonl"
    python eval/check_release.py "$RELEASE" > "$RELEASE_CHECK"
    python distinct.py > "$h/distinct.jsonl"
    (cd "$h" && sha256sum release.jsonl release-check.jsonl verified.jsonl checks.jsonl changes.jsonl) > "$h/ready"
else
    (cd "$h" && sha256sum -c ready)
fi
if [[ $mode == verify ]]; then exit 0; fi
failure=0
if [[ $mode == cpu || $mode == all ]]; then
    python workflow.py > "$h/workflow.jsonl" || failure=1
    python deploy.py > "$h/deploy.jsonl" || failure=1
    python reuse.py > "$h/reuse.jsonl" || failure=1
    python dashboard.py > "$h/dashboard.jsonl" || failure=1
    bash campaign.sh "$h" || failure=1
    python cancellation.py > "$h/cancellation.jsonl" || failure=1
    python stable.py > "$h/precision-stable.jsonl" || failure=1
    python precision_run.py cpu cpp py > "$h/precision.jsonl" || failure=1
fi
if [[ $mode == gpu || $mode == all ]]; then
    if device; then
        python precision_run.py gpu cpp dotnet julia py > "$h/gpu.jsonl" || failure=1
        echo 'Partial GPU matrix. No native edited ILGPU or CUDA.jl implementation.' >&2
        failure=1
    else
        for x in va amount2 myga transfer ulsg; do "$h/release/$x/f64/bin/pilot" gpu-build; done > "$h/ptx.jsonl" || failure=1
        echo 'Partial. GPU unmeasured.' >&2
        failure=1
    fi
fi
python summarize.py "$h"
exit "$((2*failure))"
