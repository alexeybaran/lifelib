#!/usr/bin/env bash
# The cloud verification runs (no GPU): every model and precision, GPU form checked on the CPU, CPU loop form
# shipped and timing books with 1 and 4 workers, precision tests against our own f64. Writes results/cloud/.
# PART=gpu|loop runs one half; PILOT_PTXAS=/path/to/ptxas adds register and spill counts.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/results/cloud"
O="${PILOT_OUT:-$HERE/build/out}"
mkdir -p "$R"
MODELS="${MODELS:-myga ulsg va}"
PRECS="${PRECS:-f64 f32 mixed}"
PART="${PART:-all}"
[ "$PART" = loop ] || for m in $MODELS; do
  for p in $PRECS; do
    "$HERE/run.sh" gpu-build $m $p 2>/dev/null | tail -1 > "$R/gpu-build_${m}_${p}.json"
    "$HERE/run.sh" gpu-check-cpu $m $p 2>/dev/null | tail -1 > "$R/gpu-check-cpu_${m}_${p}.json"
  done
done
[ "$PART" = gpu ] || for m in $MODELS; do
  for p in $PRECS; do
    "$HERE/run.sh" loop-build $m $p 2>/dev/null | tail -1 > "$R/loop-build_${m}_${p}.json"
    rm -rf "$O/loop/$m/$p"
    "$HERE/run.sh" loop-run $m shipped 1 $p "$O/loop/$m/$p" 2>/dev/null | tail -1 > "$R/loop-run_${m}_shipped_w1_${p}.json"
    "$HERE/run.sh" loop-run $m timing 1 $p "$O/loop/$m/$p" 2>/dev/null | tail -1 > "$R/loop-run_${m}_timing_w1_${p}.json"
    "$HERE/run.sh" loop-run $m timing 4 $p "$O/loop4/$m/$p" 2>/dev/null | tail -1 > "$R/loop-run_${m}_timing_w4_${p}.json"
  done
done
echo done
