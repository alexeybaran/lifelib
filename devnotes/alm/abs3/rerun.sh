#!/usr/bin/env bash
# ABS-3: everything behind REPORT's numbers, from a clean clone (4-core machine; time in REPORT).
#
#   bash rerun.sh            builds, core suite, ABS suite (known answers, no look-ahead, supplied
#                            tenors L, opening spread under a stress from node 0), mutations,
#                            fixture parity (live == exported == compiled), W1-ABS (export; compile
#                            of the small model, W1's inputs bound at load; compiled == exported
#                            over 600 months for rule and LP), W1-ABS timed under rule and LP (one
#                            run each, fresh process, taskset -c 0), fingerprints
#   bash rerun.sh --quick    tests and mutations only (no compile)
# W1 without ABS (the core's W1 compiled, 875 s) and the worker runs are not rerun here: their
# record is results/w1/ and results/workers/ (bench/measure_w1.sh, bench/measure_workers.sh).
# Outputs: ~/alm_build/abs3/rerun_<date>/ (copied into results/rerun/ for the report).
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
B=~/alm_build/abs3
PY=~/.venv-alm/bin/python
cd "$HERE"
OUT="$B/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
date +%s > "$OUT/t_start"
(cd ~/src/modelx-cython 2>/dev/null && git log --oneline -1) | tee "$OUT/modelx_cython.txt"

echo "== builds (named by source hash)"
$PY build_ext.py | tee "$OUT/build_ext.txt"
export ALMCORE_PATH=$($PY -c "import sys; sys.path.insert(0,'.'); import abs3_path as a; print(a.core_dir() / 'pkg')")

echo "== core suite and ABS-3 suite"
(cd ../core && $PY -m pytest -q tests 2>&1 | tail -1) | tee "$OUT/core_tests.txt"
$PY -m pytest -q -rs tests 2>&1 | tail -3 | tee "$OUT/abs_tests.txt"

echo "== numbers behind REPORT (fixture)"
$PY bench/report_numbers.py "$OUT/numbers.json" > /dev/null 2>&1
echo "== mutations (each must be caught)"
$PY bench/mutations.py "$OUT/mutations.jsonl" | tee "$OUT/mutations.txt"
[ "${1:-}" = "--quick" ] && exit 0

echo "== live == exported == compiled (fixture T = 48)"
$PY bench/parity.py build "$B/parity" > "$OUT/parity_build.txt" 2>&1
$PY bench/parity.py check "$B/parity" > "$OUT/parity.json" 2>/dev/null
$PY -c "import json; t=open('$OUT/parity.json').read(); d=json.loads(t[t.index('{'):]); print('worst rel', d['worst_rel'], 'bit-equal', d['bit_equal'])"

echo "== W1-ABS: export (its inputs), compile of the small model (T = 48, ranges to T = 600)"
$PY bench/w1abs.py build "$B/w1abs" > "$OUT/w1abs_build.txt" 2>&1
$PY bench/w1abs.py small-build "$B/w1small" compile --jobs 4 > "$OUT/w1small_build.txt" 2>&1
cp "$B/w1small/compile_stats.json" "$OUT/w1small_compile_stats.json"; cat "$OUT/w1small_compile_stats.json"; echo
for r in 0 2; do                # run 0 rule, run 2 LP: compiled small + bound == exported W1
  $PY bench/w1abs.py rows "$B/w1small" abs_model_cy $r 600 --bind "$B/w1abs" 2>/dev/null | grep '^\[' > "$OUT/rows_small_r$r.json"
  $PY bench/w1abs.py rows "$B/w1abs" abs_model $r 600 2>/dev/null | grep '^\[' > "$OUT/rows_export_r$r.json"
  $PY -c "import json; a=json.load(open('$OUT/rows_small_r$r.json')); print('W1-ABS run $r, 600 months, compiled small + bound == exported:', len(a) == 600 and a == json.load(open('$OUT/rows_export_r$r.json')))" | tee -a "$OUT/rows_equal.txt"
done

echo "== W1-ABS timed, compiled, one core: rule (run 0) and LP (run 2), one run each"
for r in 0 2; do
  taskset -c 0 $PY bench/w1abs.py run "$B/w1small" abs_model_cy $r --bind "$B/w1abs" 2>/dev/null | grep '^{' > "$OUT/w1abs_r$r.json"
  $PY -c "import json; d=json.load(open('$OUT/w1abs_r$r.json')); p=d['phases']; print('run $r: total %.1f s (abs %.1f, run %.1f), peak %.0f MB, ABS share after month 0 %.3f, units bought per decision' % (p['total'], p['abs'], p['run'], d['peak_rss_mb'], d['abs_value_share_t0']), [round(x) for x in d['flow_units_bought']])"
done

echo "== fingerprints"
$PY bench/fingerprint.py run "$B/w1abs" abs_model "$OUT/fingerprint_w1abs.jsonl" 2>/dev/null
$PY bench/fingerprint.py run "$B/parity" abs_model "$OUT/fingerprint_fixture.jsonl" 2>/dev/null
wc -l "$OUT"/fingerprint_*.jsonl
echo "elapsed s: $(( $(date +%s) - $(cat "$OUT/t_start") ))" | tee "$OUT/elapsed.txt"
