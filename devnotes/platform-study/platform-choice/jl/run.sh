#!/usr/bin/env bash
set -euo pipefail
case_id=$1 mode=$2 dest=$3
work=$(dirname "$dest")
cd "$(dirname "$0")/../../native-performance-recovery/jl"
export POC5_JULIA_ARTIFACTS="$work/artifacts" POC5_JULIA_SCRATCH="$work"
case $case_id in
  M-*|U1) base=myga-base ;;
  V-*|U2) base=amount2-2 ;;
  *) base=$case_id ;;
esac
if [[ $base != "$case_id" ]]; then
    export POC5_JULIA_EDIT="$work/model.jl"
    julia --startup-file=no ../../platform-choice/jl/edit.jl "$case_id" > "$POC5_JULIA_EDIT"
fi
bash ../../platform-choice/jl/stage.sh "$work/tree"
bash "$work/tree/native-performance-recovery/jl/replay.sh" verify "$base" "$mode" "$dest"
