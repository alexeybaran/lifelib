#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
cd "$(dirname "$0")"
action=${1:-all}
if (($#)); then shift; fi
if [[ $action == score ]]; then
    python -m unittest discover -s eval
    exec python eval/score.py "$@"
fi
export RUN=${RUN:-$(mktemp -d)}
mkdir -p "$RUN"
RUN=$(realpath "$RUN")
echo "PoC 6 scratch $RUN" >&2
P5=../native-performance-recovery
export POC5_HOME="$RUN" POC4_HOME="$RUN/p4" POC4_GOLD="$RUN/gold"
export POC4_BOOKS="$RUN/books" POC5_BOOKS="$RUN/books" POC5_OUT="$RUN/native"
export POC5_JULIA_SCRATCH="$RUN/stages" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
unset CS_REUSE_DRIVER CS_EDIT CS_BOOK CS_REUSE CS_CACHE P6_RELEASE P6_BASELINE POC5_JULIA_EDIT
mkdir -p "$RUN"/{tmp,stages,p4}
preflight() {
    git merge-base --is-ancestor "$(jq -r .base freeze.json)" HEAD
    git diff --exit-code "$(jq -r .base freeze.json)" -- ../ ':!./'
    grep -m1 'model name' /proc/cpuinfo
    bash "$P5/replay.sh" preflight
}
reference() {
    python "$P5/eval/verify.py" reference --out "$RUN" --resume > "$RUN/reference.jsonl"
    python "$P5/eval/verify.py" reference --out "$RUN" --resume --case new3-2 --case new4-2 --case new4-3 > "$RUN/extensions.jsonl"
    python eval/gold.py "$RUN" > "$RUN/gold.jsonl"
}
verify() {
    if [[ ! -f $RUN/native/cs/driver/bin/Trial.dll && " $* " != *" --collect "* && ( " $* " != *" --route "* || " $* " == *" --route C "* ) ]]; then
        bash "$P5/cs/replay.sh" build-driver
    fi
    if [[ $# == 0 || ( $# == 1 && $1 == --resume ) ]]; then
        local route key
        local -a opts
        for route in P C J; do
            opts=()
            while read -r key; do opts+=(--case "$key"); done < <(
                jq -r --arg r "$route" 'select(.route==$r and .status!="missing" and .mode=="recursive") | .case' evidence/runs.jsonl |
                  awk '/^(myga-|amount2-2)/ {print;next} {other[++n]=$0} END {for(i=1;i<=n;i++)print other[i]}')
            python eval/screen.py "$RUN" --route "$route" "${opts[@]}" "$@" || {
                local code=$?
                [[ $code == 2 ]] || return "$code"
            }
        done
        python eval/screen.py "$RUN" --collect
    else
        python eval/screen.py "$RUN" "$@"
    fi
}
audit() {
    python eval/orders.py "$RUN" > "$RUN/orders.jsonl"
    python p/order.py "$RUN" > "$RUN/p-order.jsonl"
    python eval/faults.py "$RUN" > "$RUN/faults.jsonl"
    python eval/boundary.py "$RUN" > "$RUN/boundary.jsonl"
    python eval/live_keys.py "$RUN" > "$RUN/live-keys.jsonl"
    python eval/application.py "$RUN" > "$RUN/application.jsonl"
    python p/regressions.py "$RUN" > "$RUN/p-regressions.jsonl"
    python eval/alternate.py "$RUN" > "$RUN/alternate.jsonl"
    python cs/isolate.py "$RUN" > "$RUN/c-isolated.jsonl"
    python jl/isolate.py "$RUN" > "$RUN/j-isolated.jsonl"
    local stage
    stage=$(mktemp -d "$RUN/isolated.XXXXXX")
    bash p/isolate.sh "$stage" M-forward M-reverse myga-base myga-transfer
    python p/audit.py "$stage" "$RUN" > "$RUN/p-isolated.jsonl"
}
interactive() {
    python p/interactive.py "$RUN/gold" > "$RUN/p-interactive.jsonl"
    python p/interactive.py "$RUN/gold" bash cs/resident.sh > "$RUN/session-c.jsonl"
    python p/interactive.py "$RUN/gold" python jl/resident.py > "$RUN/session-j.jsonl"
}
package() {
    python p/package.py "$RUN" --isolate > "$RUN/p-package.jsonl"
    python cs/package.py "$RUN" > "$RUN/c-package.jsonl"
    python jl/package.py "$RUN" > "$RUN/j-package.jsonl"
}
case "$action" in
  preflight|reference|verify|audit|interactive|package) "$action" "$@" ;;
  latency) flock "$RUN/clock.lock" python eval/latency.py "$RUN" "$@" > "$RUN/latency.jsonl" ;;
  bridges) python eval/bridges.py "$RUN" > "$RUN/bridges.jsonl" ;;
  bench)
    flock "$RUN/clock.lock" python eval/triad.py "$RUN" "$@"
    cp "$RUN/triad/"{blocks.jsonl,builds.jsonl} "$RUN/"
    python eval/audit_blocks.py "$RUN" > "$RUN/audit-blocks.jsonl" ;;
  pairs) flock "$RUN/clock.lock" python eval/paired.py --out "$RUN" "$@" ;;
  all)
    status=0
    [[ $# == 0 ]] || { echo "Use filters with individual stages" >&2; exit 64; }
    for step in preflight reference verify audit interactive package latency bench; do
        bash "$0" "$step" "$@" || status=2
    done
    echo "Fresh results in $RUN. Qualification incomplete." >&2
    if [[ -f $RUN/triad/blocks.jsonl ]]; then cp "$RUN/triad/blocks.jsonl" "$RUN/"; fi
    bash "$0" score --evidence "$RUN" --out "$RUN/scores"
    exit "$status" ;;
  *) echo "Unknown stage $action" >&2; exit 64 ;;
esac
