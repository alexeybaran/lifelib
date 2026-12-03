#!/usr/bin/env bash
# ABS-3: everything behind REPORT's numbers, from a clean clone (4-core machine; time in REPORT).
#
#   bash rerun.sh            tests, core tests, mutations, fixture parity (build + check), W1-ABS
#                            (export + compile), W1 without ABS (core, export + compile), the timed
#                            runs (fresh process each, taskset -c 0), fingerprints, workers
#   bash rerun.sh --quick    tests and mutations only (no compile)
# Outputs: ~/alm_build/abs3/rerun_<date>/ (copied by hand into results/ for the report).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
B=~/alm_build/abs3
PY=~/.venv-alm/bin/python
PYT=~/.venv-alm-ft/bin/python
N=${N_REPEATS:-7}
cd "$HERE"
OUT="$B/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
date +%s > "$OUT/t_start"

echo "== builds (named by source hash)"
$PY build_ext.py | tee "$OUT/build_ext.txt"
$PYT build_ext.py >> "$OUT/build_ext.txt"
export ALMCORE_PATH=$($PY -c "import sys; sys.path.insert(0,'.'); import abs3_path as a; print(a.core_dir() / 'pkg')")

echo "== core suite (with the core changes) and ABS-3 suite"
(cd ../core && $PY -m pytest -q tests 2>&1 | tail -1) | tee "$OUT/core_tests.txt"
$PY -m pytest -q tests 2>&1 | tail -2 | tee "$OUT/abs_tests.txt"

echo "== mutations (each must be caught)"
$PY bench/mutations.py "$OUT/mutations.jsonl" | tee "$OUT/mutations.txt"
[ "${1:-}" = "--quick" ] && exit 0

echo "== live == exported == compiled (fixture T = 48)"
$PY bench/parity.py build "$B/parity" > "$OUT/parity_build.txt" 2>&1
$PY bench/parity.py check "$B/parity" > "$OUT/parity.json" 2>/dev/null
$PY -c "import json; t=open('$OUT/parity.json').read(); d=json.loads(t[t.index('{'):]); print('worst rel', d['worst_rel'], 'bit-equal', d['bit_equal'])"

echo "== W1 without ABS (the core's, here) and W1-ABS: export + compile (one compile at a time)"
export ALM_BUILD=$B/core_w1
(cd ../core && $PY bench/w1_build.py "$B/w1core" compile > "$OUT/w1core_build.txt" 2>&1)
$PY bench/w1abs.py opening "$B/w1core" | tee "$OUT/w1abs_opening.json"
$PY bench/w1abs.py build "$B/w1abs" compile > "$OUT/w1abs_build.txt" 2>&1
cat "$B/w1abs/compile_stats.json" "$B/w1core/compile_stats.json"

echo "== timed runs: fresh process, taskset -c 0, $N repeats (W1 rule run 0; LP run 2 x3)"
for i in $(seq "$N"); do
  (cd ../core && taskset -c 0 $PY bench/w1.py "$B/w1core" core_model_cy 0 2>/dev/null | grep '^{') >> "$OUT/w1core_r0.jsonl"
  taskset -c 0 $PY bench/w1abs.py run "$B/w1abs" abs_model_cy 0 2>/dev/null | grep '^{' >> "$OUT/w1abs_r0.jsonl"
done
for i in 1 2 3; do
  (cd ../core && taskset -c 0 $PY bench/w1.py "$B/w1core" core_model_cy 2 2>/dev/null | grep '^{') >> "$OUT/w1core_r2.jsonl"
  taskset -c 0 $PY bench/w1abs.py run "$B/w1abs" abs_model_cy 2 2>/dev/null | grep '^{' >> "$OUT/w1abs_r2.jsonl"
done
$PY bench/summarize.py "$OUT" | tee "$OUT/summary.txt"

echo "== workers (3.14t, exported, annuity liabilities, 4 G2++ paths): 1 vs 4"
ALMCORE_PATH=$($PYT -c "import sys; sys.path.insert(0,'.'); import abs3_path as a; print(a.core_dir() / 'pkg')") \
  $PYT bench/w1abs.py par-build "$B/w1abs_par" > /dev/null 2>&1
for w in 1 4; do
  ALMCORE_PATH=$($PYT -c "import sys; sys.path.insert(0,'.'); import abs3_path as a; print(a.core_dir() / 'pkg')") \
    $PYT bench/w1abs.py par-run "$B/w1abs_par" abs_model $w 4 2>/dev/null | grep '^{' >> "$OUT/workers.jsonl"
done
cat "$OUT/workers.jsonl"

echo "== fingerprints"
$PY bench/fingerprint.py run "$B/w1abs" abs_model "$OUT/fingerprint_w1abs.jsonl" 2>/dev/null
$PY bench/fingerprint.py run "$B/parity" abs_model "$OUT/fingerprint_fixture.jsonl" 2>/dev/null
wc -l "$OUT"/fingerprint_*.jsonl
echo "elapsed s: $(( $(date +%s) - $(cat "$OUT/t_start") ))" | tee "$OUT/elapsed.txt"
