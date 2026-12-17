#!/usr/bin/env bash
set -euo pipefail
here=$(realpath "$(dirname "$0")")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export POC7_REPLAY=1 POC7_HANDOVER=1 POC7_COMPACT=1 POC7_WIDE=1 POC7_TURBO=1 POC7_PILOT_SPACE=1
unset POC7_FULL_MEMO POC7_JULIA_PROFILE POC7_CSV_ROOT
for mode in recursive cpu; do
    export POC7_REPORT_MODE=$mode
    test=test_pilot_replay.jl
    if [[ $mode == cpu ]]; then
        export POC7_VA22=1 POC7_FLUSH=1 POC7_INTERIOR=1 POC7_DENSE=1 POC7_RANGE=1
        test=replay_schedule_test.jl
    fi
    bash "$here/../jl/stage.sh" "$work/$mode"
    (cd "$work/$mode/native-performance-recovery/jl" && julia --threads=2 --startup-file=no -O0 "$here/$test")
done
