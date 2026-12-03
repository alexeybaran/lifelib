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

echo "== numbers behind REPORT (fixture)"
$PY bench/report_numbers.py "$OUT/numbers.json" > /dev/null 2>&1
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
$PY bench/w1abs.py build "$B/w1abs" > "$OUT/w1abs_build.txt" 2>&1          # W1-ABS export: its inputs
# W1-ABS is compiled from a small model (T = 48, the 18-unit book, 12-loan deals; ranges declared
# for T <= 600) and runs W1 with W1's inputs bound at load (absmodel.compile.bind)
$PY bench/w1abs.py small-build "$B/w1small" compile --jobs 4 > "$OUT/w1small_build.txt" 2>&1
cat "$B/w1small/compile_stats.json" "$B/w1core/compile_stats.json"
$PY bench/w1abs.py rows "$B/w1small" abs_model_cy 0 600 --bind "$B/w1abs" 2>/dev/null | grep '^\[' > "$OUT/rows_small.json"
$PY bench/w1abs.py rows "$B/w1abs" abs_model 0 600 2>/dev/null | grep '^\[' > "$OUT/rows_export.json"
$PY -c "import json; print('W1-ABS 600 months, compiled small + bound == exported W1:', json.load(open('$OUT/rows_small.json')) == json.load(open('$OUT/rows_export.json')))"

echo "== timed runs: fresh process, taskset -c 0, alternating core / ABS; run 0 x $N, run 2 x 3"
bash bench/measure_w1.sh "$OUT/w1" "$N" 3
$PY bench/summarize.py "$OUT/w1" | tee "$OUT/summary.txt"
for i in 1 2 3; do for r in on off; do          # the ABS phase with and without its risk
  taskset -c 0 $PY bench/w1abs.py abs-only "$B/w1small" abs_model_cy $r --bind "$B/w1abs" 2>/dev/null | grep '^{' >> "$OUT/w1/abs_risk_split.jsonl"
done; done

echo "== workers (3.14t, exported, annuity liabilities, 4 G2++ paths): 1 vs 4, with and without ABS"
bash bench/measure_workers.sh "$OUT/workers"

echo "== fingerprints"
$PY bench/fingerprint.py run "$B/w1abs" abs_model "$OUT/fingerprint_w1abs.jsonl" 2>/dev/null
$PY bench/fingerprint.py run "$B/parity" abs_model "$OUT/fingerprint_fixture.jsonl" 2>/dev/null
wc -l "$OUT"/fingerprint_*.jsonl
echo "elapsed s: $(( $(date +%s) - $(cat "$OUT/t_start") ))" | tee "$OUT/elapsed.txt"
