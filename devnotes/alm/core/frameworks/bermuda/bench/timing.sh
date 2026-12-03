#!/usr/bin/env bash
# FW-1 timing protocol at W1 size: fresh process per measurement, pinned (taskset / per-worker
# affinity), absolute wall times, the per-path and per-worker split and peak RSS in each line.
# usage: bash bench/timing.sh OUT KEY REPEATS1 REPEATS4 [PKG [DIR [BIND]]]
#   (the first W1 measurements: the W1-size compile in $B/w1cmp, no BIND; since the owner's
#   compile direction: DIR=$B/smallcmp_<hash>, BIND="--bind $B/w1exp_<hash>:fw1_w1", the
#   hash from bench/src_hash.sh)
#   KEY 0 exact (default), 1 rule, 2 fast; REPEATS1 / REPEATS4: repeats with 1 / 4 worker processes
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1; KEY=$2; R1=$3; R4=$4; PKG=${5:-core_model_cy}
B=${ALM_BUILD:-~/alm_build/fw1}
DIR=${6:-$B/w1cmp}; BIND=${7:-}
B=${ALM_BUILD:-~/alm_build/fw1}
PY=${PY:-~/.venv-alm/bin/python}
cd "$HERE/.."
mkdir -p "$OUT"
for rep in $(seq 1 "$R4"); do
  uptime >> "$OUT/uptime.txt"
  $PY bench/w1_fw1.py solve "$DIR" "$PKG" "$KEY" --procs 4 --cpus 0,1,2,3 $BIND >> "$OUT/timing_${PKG}_${KEY}_4.jsonl"
done
for rep in $(seq 1 "$R1"); do
  uptime >> "$OUT/uptime.txt"
  $PY bench/w1_fw1.py solve "$DIR" "$PKG" "$KEY" --procs 1 --cpus 0 $BIND >> "$OUT/timing_${PKG}_${KEY}_1.jsonl"
done
