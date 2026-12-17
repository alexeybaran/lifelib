#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ ${1:-} == csv-check ]]; then shift; exec bash "$here/csv_trace.sh" "$@"; fi
if [[ ${1:-} == standalone ]]; then
    shift
    if [[ ${1:-} == P ]]; then shift; exec python "$here/csv_worker.py" "$@"; fi
    exec bash "$here/native_run.sh" "$@"
fi
cd "$here/../../../.."
p6=$(dirname "$here")
p5=$PWD/devnotes/platform-study/native-performance-recovery
action=${1:-all}
if (($#)); then shift; fi
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export RUN=$(realpath -m "${RUN:?set RUN to a dedicated scratch directory}")
mkdir -p "$RUN"/{tmp,stages,p4}
export POC5_HOME=$RUN POC5_OUT=$RUN/native POC4_HOME=$RUN/p4 POC4_GOLD=$RUN/gold
export POC4_BOOKS=$RUN/books POC5_BOOKS=$RUN/books POC5_JULIA_SCRATCH=$RUN/stages
export DOTNET_NOLOGO=1 DOTNET_CLI_TELEMETRY_OPTOUT=1
unset CS_REUSE_DRIVER CS_EDIT CS_BOOK CS_REUSE CS_CACHE P6_RELEASE P6_BASELINE POC5_JULIA_EDIT
if [[ $action == native || $action == compact || $action == inline || $action == memo || $action == wide || $action == turbo || $action == reuse || $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then
    unset CS_MEMO_ROWS POC7_DENSE POC7_RANGE POC7_INTERIOR POC7_FLUSH CS_FAST CS_PREFIX CS_PARTITION CS_VA22 POC7_VA22 CS_TURBO POC7_TURBO CS_INLINE_SAFE POC7_ACTIVE_VECTOR POC7_FULL_MEMO CS_WIDE POC7_WIDE
    if [[ $action == rows ]]; then export CS_MEMO_ROWS=1; fi
    if [[ $action == dense || $action == rows ]]; then export POC7_DENSE=1 POC7_RANGE=1; fi
    if [[ $action == interior || $action == dense || $action == rows ]]; then export POC7_INTERIOR=1; fi
    if [[ $action == fast || $action == interior || $action == dense || $action == rows ]]; then export POC7_FLUSH=1 CS_FAST=1 POC7_ACTIVE_VECTOR=1; fi
    if [[ $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then export CS_PREFIX=1; fi
    if [[ $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then export CS_PARTITION=24; fi
    if [[ $action == reuse || $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then export POC7_VA22=1 CS_VA22=1; fi
    if [[ $action == turbo || $action == reuse || $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then export POC7_TURBO=1 CS_TURBO=1; fi
    if [[ $action == wide || $action == turbo || $action == reuse || $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then
        export CS_INLINE_SAFE=1 CS_WIDE=1 POC7_WIDE=1
    fi
    if [[ $action == memo ]]; then export POC7_FULL_MEMO=1; fi
    export POC7_HANDOVER=1 CS_HANDOVER=1 CS_SCHEDULE=handover
    export POC7_NATIVE_DIR="$here"
    export POC7_CONTROL_DEPOT="$RUN/depot:"
    if [[ $action == inline ]]; then
        export CS_INLINE_SAFE=1 POC7_ACTIVE_VECTOR=1
    fi
    if [[ $action == compact || $action == inline || $action == memo || $action == wide || $action == turbo || $action == reuse || $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ]]; then
        export CS_SCHEDULE=compact CS_HANDOVER_HOT=1 POC7_COMPACT=1 POC7_PILOT_SPACE=1
    else
        unset CS_HANDOVER_HOT POC7_COMPACT POC7_PILOT_SPACE
    fi
    export RUN="$RUN/$action-handover"
    mkdir -p "$RUN"
    for input in gold books; do
        # References are inputs here. Never regenerate through a shared symlink.
        if [[ -L $RUN/$input && ( ${1:-all} == all || ${1:-all} == reference ) ]]; then
            echo "Refusing to overwrite shared $input via $RUN/$input" >&2
            exit 2
        fi
        if [[ ! -e $RUN/$input && -d $RUN/../$input ]]; then
            cp -a --reflink=auto "$RUN/../$input" "$RUN/$input"
        fi
    done
    if [[ ( $action == wide || $action == turbo || $action == reuse || $action == split || $action == prefix || $action == fast || $action == interior || $action == dense || $action == rows ) && ${1:-} == compare && " $* " == *" --route P "* ]]; then
        if [[ ! -e $RUN/inc && -d $RUN/../inc ]]; then ln -s "$RUN/../inc" "$RUN/inc"; fi
        for model in myga-base myga-transfer base-2 amount2-2 ulsg-base S-fee; do
            if [[ ! -e $RUN/screen/P/$model && -d $RUN/../screen/P/$model ]]; then
                mkdir -p "$RUN/screen/P"
                cp -a --reflink=auto "$RUN/../screen/P/$model" "$RUN/screen/P/"
            fi
        done
    fi
    exec bash "$here/replay.sh" "$@"
fi
case "$action" in
  preflight)
    git merge-base --is-ancestor "$(jq -r .base "$here/freeze.json")" HEAD
    test "$(git -C "${KIT:?set KIT to the toolkit checkout}" rev-parse HEAD)" = "$(jq -r .toolkit "$here/freeze.json")"
    python -m unittest discover -s "$p6/release" -p test_report.py
    python "$p6/release/report.py"
    bash "$p5/replay.sh" preflight
    python "$here/manifest.py" > "$RUN/manifest.json"
    julia --startup-file=no "$here/test_clock.jl"
    julia -O0 --startup-file=no "$here/j_keys_test.jl"
    python -m unittest discover -s "$here" ;;
  reference)
    bash "$p6/replay.sh" reference
    python "$here/ulsg_reference.py" | tee "$RUN/ulsg.log"
    python "$here/truth.py" "$RUN" > "$RUN/extra.jsonl" ;;
  verify)
    if [[ " $* " != *" --route "* || " $* " == *" --route C "* ]]; then
        (source "$here/runtime.sh"; bash "$p5/cs/replay.sh" build-driver)
    fi
    python "$here/trial.py" verify "$RUN" "$@" ;;
  collect|score) python "$here/trial.py" "$action" "$RUN" "$@" ;;
  simplify) source "$here/runtime.sh"; python "$here/simplify.py" "$@" ;;
  safety)
    python "$here/safety.py" > "$RUN/safety7.jsonl"
    python "$here/adjacent.py" > "$RUN/adjacent.jsonl"
    python "$p6/eval/boundary.py" "$RUN" > "$RUN/boundary7.jsonl" ;;
  faults)
    python "$here/probe_va.py" --allow-changes > "$RUN/after-preview.json"
    python "$here/probe_va.py" --allow-changes --release > "$RUN/after-release.json"
    python "$p6/eval/faults.py" "$RUN" > "$RUN/faults.jsonl" ;;
  profile) bash "$here/jit.sh"; python "$here/diagnostics.py" "$RUN" ;;
  interrupt) source "$here/runtime.sh"; python "$here/interrupt.py" "$@" ;;
  session) python "$here/session.py" "$RUN" > "$RUN/session7.jsonl"; bash "$p6/replay.sh" interactive ;;
  package) bash "$p6/replay.sh" package ;;
  audit)
    python "$here/audit_history.py"
    python "$here/audit.py" "$RUN"
    python "$here/ledger.py" "$RUN" ;;
  measurements) source "$here/runtime.sh"; python "$here/wide_screen.py" "$@" ;;
  compare) source "$here/runtime.sh"; exec python "$here/migration.py" "$@" ;;
  native-check) bash "$here/native_check.sh" ;;
  julia-probe) source "$here/runtime.sh"; python "$here/j_probe.py" "$@" ;;
  development) python "$here/screen_report.py" "$RUN" ;;
  cs-gap) source "$here/runtime.sh"; python "$here/cs_gap.py" "$@" ;;
  experiment-p) source "$here/runtime.sh"; python "$here/p_experiment.py" "$@" ;;
  experiment-j) source "$here/runtime.sh"; python "$here/j_experiment.py" "$@" ;;
  independent) python "$here/independent_audit.py" "$@" ;;
  lifecycle) python "$here/lifecycle.py" "$@" ;;
  bench) source "$here/runtime.sh"; python "$here/campaign.py" "$@" ;;
  incumbent) source "$here/runtime.sh"; python "$here/incumbent.py" "$@" ;;
  all)
    status=0
    for stage in preflight reference verify faults safety profile session package audit score; do
        bash "$here/replay.sh" "$stage" || status=2
    done
    bash "$here/replay.sh" incumbent setup || exit 2
    bash "$here/replay.sh" bench prepare || exit 2
    bash "$here/replay.sh" bench screen --resume || status=2
    exit "$status" ;;
  *) echo "Unknown stage $action" >&2; exit 64 ;;
esac
