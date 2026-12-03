#!/usr/bin/env bash
# FW-1 timing protocol at W1 size: fresh process per measurement, pinned (taskset / per-worker
# affinity), absolute wall times, the per-path and per-worker split and peak RSS in each line.
# usage: bash bench/timing.sh OUT KEY REPEATS1 REPEATS4 [PKG]
#   KEY 0 rule, 1 exact, 2 fast; REPEATS1 / REPEATS4: repeats with 1 / 4 worker processes
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1; KEY=$2; R1=$3; R4=$4; PKG=${5:-core_model_cy}
B=${ALM_BUILD:-~/alm_build/fw1}
PY=${PY:-~/.venv-alm/bin/python}
cd "$HERE/.."
mkdir -p "$OUT"
for rep in $(seq 1 "$R4"); do
  uptime >> "$OUT/uptime.txt"
  $PY bench/w1_fw1.py solve "$B/w1cmp" "$PKG" "$KEY" --procs 4 --cpus 0,1,2,3 >> "$OUT/timing_${PKG}_${KEY}_4.jsonl"
done
for rep in $(seq 1 "$R1"); do
  uptime >> "$OUT/uptime.txt"
  $PY bench/w1_fw1.py solve "$B/w1cmp" "$PKG" "$KEY" --procs 1 --cpus 0 >> "$OUT/timing_${PKG}_${KEY}_1.jsonl"
done
