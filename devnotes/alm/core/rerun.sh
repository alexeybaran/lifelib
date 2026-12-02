#!/usr/bin/env bash
# CORE-1: tests and headline numbers from built artifacts (10 min measured, 4-core machine).
#
# Builds (outside the repository, ~/alm_build/core1), made once (README "Build"):
#   python build_ext.py                                   # kernels, 3.13 (~1 min)
#   ~/.venv-alm-ft/bin/python build_ext.py ~/alm_build/core1/pkg314t   # kernels, 3.14t
#   python bench/w1_build.py ~/alm_build/core1/w1exp      # W1 export (T = 600)
#   python bench/w1_build.py ~/alm_build/core1/w1cmp compile          # W1 compiled (~17 min)
#   python bench/parity.py build ~/alm_build/core1/parity             # parity model (~15 min)
#   python bench/cohorts.py build ~/alm_build/core1/cohorts           # many small cohorts
#   python bench/parallel.py build ~/alm_build/core1/par 600 5000     # scenarios in parallel
# usage: bash rerun.sh [--full]   (--full: W1 compiled 7 repeats and the cohorts table)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
B=~/alm_build/core1
PY=~/.venv-alm/bin/python
PYT=~/.venv-alm-ft/bin/python
cd "$HERE"
OUT="$B/rerun_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUT"
uptime | tee "$OUT/uptime_start.txt"
[ -d "$B/pkg/almcore" ] || $PY build_ext.py > "$OUT/build_ext.log" 2>&1

echo "== library tests: compiled kernels, then pure Python"
$PY -m pytest -q tests/test_almcore.py 2>&1 | tail -1
ALMCORE_PURE=1 $PY -m pytest -q tests/test_almcore.py 2>&1 | tail -1
echo "== model tests (exported test model, T = 36) and live-modelx tests"
$PY -m pytest -q tests/test_model.py 2>&1 | tail -1
$PY -m pytest -q tests/test_live.py 2>&1 | tail -1

echo "== live == exported == compiled (T = 36; 3 paths x 4 runs)"
if [ -d "$B/parity/core_model_cy" ]; then
  $PY bench/parity.py check "$B/parity" > "$OUT/parity.json" 2>/dev/null
  # (HiGHS prints a banner on stdout: the JSON starts at the first '{')
  $PY -c "import json; t=open('$OUT/parity.json').read(); d=json.loads(t[t.index('{'):]); print('worst rel', d['worst_rel'], 'bit-equal', d['bit_equal'])"
fi

echo "== W1: 600 months, 5,000-unit sustained book, ~1,000 candidates x 49 decisions (one core)"
N=1; [ "${1:-}" = "--full" ] && N=7
for i in $(seq "$N"); do
  taskset -c 0 $PY bench/w1.py "$B/w1cmp" core_model_cy 0 2>/dev/null | grep '^{' >> "$OUT/w1_compiled.jsonl"
done
taskset -c 0 $PY bench/w1.py "$B/w1cmp" core_model_cy 1 2>/dev/null | grep '^{' >> "$OUT/w1_compiled_selective.jsonl"
$PY bench/summarize.py w1 "$OUT"/w1_compiled*.jsonl

echo "== scenarios in parallel (exported, 3.14t, annuity liabilities): 1 / 4 workers, 4 paths"
for w in 1 4; do
  ALMCORE_PATH=$B/pkg314t $PYT bench/parallel.py run "$B/par" core_model $w 4 2>/dev/null | grep '^{' >> "$OUT/parallel.jsonl"
done
$PY bench/summarize.py parallel "$OUT/parallel.jsonl"

if [ "${1:-}" = "--full" ]; then
  echo "== many small cohorts: monthly decisions, 240 months (merge off / every decision / >12 / >48)"
  for r in 0 1 2 3; do
    taskset -c 0 $PY bench/cohorts.py run "$B/cohorts" $r 2>/dev/null | grep '^{' >> "$OUT/cohorts.jsonl"
  done
  $PY bench/summarize.py cohorts "$OUT/cohorts.jsonl"
fi
uptime | tee "$OUT/uptime_end.txt"
echo "raw output: $OUT"
