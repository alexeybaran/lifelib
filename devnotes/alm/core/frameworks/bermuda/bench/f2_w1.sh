#!/usr/bin/env bash
# F2 at W1 size on two paths (orchestrator, 2026-12-03: no full nine-path tables before the
# rebase onto CORE-1's head; the cash-rate fix moves every BEL).  The model compiled from the
# small build (T = 48, ranges for 600; funding twins in the trace) with W1's inputs bound at
# load: the bound case against the exported one; paths 2000 and 2004 with the solver after F2
# (close, the default) and before it (close=0), exact and rule, 2 pinned worker processes
# each (two solves at a time on the 4 CPUs); exact again on 1 worker in the reversed order.
# usage: bash bench/f2_w1.sh OUT [H]     (H: the build hash, default bench/src_hash.sh)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=$1
cd "$HERE/.."
H=${2:-$(bash bench/src_hash.sh)}
B=${ALM_BUILD:-~/alm_build/fw1}
PY=${PY:-~/.venv-alm/bin/python}
EXP="$B/w1exp_$H"; CMP="$B/smallcmp_$H"
BIND="--bind $EXP:fw1_w1"
P=2000,2004
mkdir -p "$OUT"
echo "sources $H" | tee "$OUT/uptime.txt"
cp "$CMP/compile_stats.json" "$OUT/compile_stats_small.json"
$PY bench/bind_check.py "$EXP" fw1_w1 "$CMP" core_model_cy "$OUT/bind_check.json" | tail -1 | cut -c1-300
for key in 0 1; do
  name=$([ $key = 0 ] && echo exact || echo rule)
  uptime >> "$OUT/uptime.txt"
  $PY bench/w1_fw1.py solve "$CMP" core_model_cy $key --procs 2 --cpus 0,1 --paths $P $BIND \
      > "$OUT/w1_${name}_2.json" &
  $PY bench/w1_fw1.py solve "$CMP" core_model_cy $key --procs 2 --cpus 2,3 --paths $P $BIND \
      --opts close=0 > "$OUT/w1_${name}_2_before.json" &
  wait
done
uptime >> "$OUT/uptime.txt"
$PY bench/w1_fw1.py solve "$CMP" core_model_cy 0 --procs 1 --cpus 0 --paths $P --order 2004,2000 \
    $BIND > "$OUT/w1_exact_1_reversed.json"
$PY bench/f2_table.py "$OUT" | tee "$OUT/f2.md"
