#!/usr/bin/env bash
# FW-1 (Bermuda SBA funding solve) and PREM-1 (premium calibration): tests and the headline
# numbers, from a clean clone.  Builds go to $ALM_BUILD (default ~/alm_build/fw1), never into
# the repository.  4-core machine assumed (taskset 0-3).
#
# usage: bash rerun.sh            # tests, builds if missing, known answers, PREM-1, parity,
#                                 # headline (exact 4 and 1 workers, rule 4; one repeat each),
#                                 # fingerprint  (measured: 1,583 s with the builds present;
#                                 # ~51 min from a clean clone: + compiles 758 s and 696 s)
#        bash rerun.sh --full     # + the timing protocol (3 repeats, every inner strategy),
#                                 # monotonicity scans, memory 1/9/27, order independence
#                                 # (several hours: the LP strategies dominate)
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)   # (moved to bench/ at milestone 1)
CORE=$(cd "$HERE/../.." && pwd)
export ALM_BUILD=${ALM_BUILD:-~/alm_build/fw1}
B=$ALM_BUILD
PY=${PY:-~/.venv-alm/bin/python}
FULL=${1:-}
OUT="$B/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
T0=$(date +%s)

# builds named by a hash of the sources that make them (a stale build is never reused)
H=$(bash "$HERE/bench/src_hash.sh")
W1EXP="$B/w1exp_$H"; SMALLCMP="$B/smallcmp_$H"; SMALL="$B/small_$H"
echo "sources $H"

cd "$CORE"
[ -d "$B/pkg/almcore" ] || $PY build_ext.py "$B/pkg" > "$OUT/build_ext.log" 2>&1

echo "== tests: framework (solver, model, pricing) and the core tests FW-1 added"
$PY -m pytest -q frameworks/tests 2>&1 | tail -1
$PY -m pytest -q tests/test_almcore.py -k haircut 2>&1 | tail -1
$PY -m pytest -q tests/test_live.py -k no_units 2>&1 | tail -1
echo "== tests can fail: the mutation batch"
$PY frameworks/bermuda/bench/mutations.py 2>/dev/null | tail -1

cd "$HERE"
echo "== builds: W1 exported (inputs); the model compiled from a small build (T = 48, ranges for"
echo "   T = 600; owner 2026-12-03), W1's inputs bound at load; the small parity fixture compiled"
[ -d "$W1EXP/fw1_w1" ] || $PY bench/w1_fw1.py build "$W1EXP" > "$OUT/w1_export.log" 2>&1
[ -d "$SMALLCMP/core_model_cy" ] || $PY bench/w1_fw1.py compile-small "$SMALLCMP" > "$OUT/smallcmp.log" 2>&1
cat "$SMALLCMP/compile_stats.json" 2>/dev/null | tr -d '\n'; echo
[ -d "$SMALL/core_model_cy" ] || $PY bench/small.py compile "$SMALL" > "$OUT/small_compile.log" 2>&1
cat "$SMALL/compile_stats.json" 2>/dev/null | tr -d '\n'; echo

echo "== books with known answers (live; matched book, orderings) and PREM-1"
$PY bench/known.py "$OUT/known.json" 2>/dev/null
$PY ../pricing/bench_prem.py "$OUT/prem.json" 2>/dev/null

echo "== live == exported == compiled (small fixture, T = 36, 9 paths x 3 inner strategies)"
for rt in live export compiled; do
  taskset -c 0 $PY bench/small.py solve $rt "$SMALL" "$OUT/parity_$rt.json" 2>/dev/null | tail -1
done
$PY bench/small.py compare "$OUT/parity_live.json" "$OUT/parity_export.json" "$OUT/parity_compiled.json" \
  | tee "$OUT/parity_compare.json" | grep -E '"(a|b|max_dx|x_bit_equal|same_trials_and_predicates)"'

echo "== the bound large case equals the exported one (W1 trials, every configuration)"
$PY bench/bind_check.py "$W1EXP" fw1_w1 "$SMALLCMP" core_model_cy "$OUT/bind_check.json" | tail -1 | cut -c1-200

echo "== F2 (fewer trials): small fixture before (close=0) / after; W1 paths 2000, 2004 (two"
echo "   solves at a time, 2 workers each), order and worker count"
$PY bench/fewer.py solve "$SMALL" core_model_cy 0,1,2 "$OUT/f2_small_before.json" close=0 2>/dev/null
$PY bench/fewer.py solve "$SMALL" core_model_cy 0,1,2 "$OUT/f2_small_after.json" 2>/dev/null
$PY bench/fewer.py compare "$OUT/f2_small_before.json" "$OUT/f2_small_after.json" > "$OUT/f2_small.json"
bash bench/f2_w1.sh "$OUT/f2_w1" "$H" | tail -n 16

echo "== headline: nine paths at W1 size, compiled (bound), the optimiser 'exact' (the default;"
echo "   key 0), 4 workers and 1 worker (fresh processes); then rule (key 1) on 4 workers"
BIND="--bind $W1EXP:fw1_w1"
$PY bench/w1_fw1.py solve "$SMALLCMP" core_model_cy 0 --procs 4 --cpus 0,1,2,3 $BIND > "$OUT/w1_exact_4.json"
taskset -c 0 $PY bench/w1_fw1.py solve "$SMALLCMP" core_model_cy 0 --procs 1 --cpus 0 $BIND > "$OUT/w1_exact_1.json"
$PY bench/w1_fw1.py solve "$SMALLCMP" core_model_cy 1 --procs 4 --cpus 0,1,2,3 $BIND > "$OUT/w1_rule_4.json"
$PY bench/report.py nine "$OUT/w1_exact_4.json" "$OUT/w1_rule_4.json"
$PY bench/order.py repeats "$OUT/w1_exact_4.json" "$OUT/w1_exact_1.json" | head -c 300; echo

echo "== input fingerprint (compare with: python bench/fingerprint.py compare A B)"
$PY bench/fingerprint.py run "$W1EXP" fw1_w1 > "$OUT/fingerprint.jsonl" 2>/dev/null
wc -l < "$OUT/fingerprint.jsonl"

if [ "$FULL" = "--full" ]; then
  echo "== timing protocol: 3 repeats per (strategy, workers)"
  for key in 0 1 2; do
    for rep in 1 2 3; do
      taskset -c 0 $PY bench/w1_fw1.py solve "$SMALLCMP" core_model_cy $key --procs 1 --cpus 0 $BIND >> "$OUT/timing_${key}_1.jsonl"
      $PY bench/w1_fw1.py solve "$SMALLCMP" core_model_cy $key --procs 4 --cpus 0,1,2,3 $BIND >> "$OUT/timing_${key}_4.jsonl"
    done
  done
  $PY bench/report.py timing "$OUT"/timing_*.jsonl
  echo "== monotonicity scans, memory, order independence (exact)"
  W1EXP="$W1EXP" SMALLCMP="$SMALLCMP" bash bench/props.sh "$OUT"
fi
echo "elapsed $(( $(date +%s) - T0 )) s; outputs in $OUT"
