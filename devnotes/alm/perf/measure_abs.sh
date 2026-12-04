#!/usr/bin/env bash
# W1 with ABS (3): builds (ABS-3's kernels, the W1-ABS export, the small compiled model) and
# the measurements, one core, fresh process each, resumable as measure.sh.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export HOME=/root
export PYTHONPATH=${PYTHONPATH:-/home/user/alm_build/review-plat1}
export ALM_BUILD=${ALM_BUILD:-/root/alm_build/perf}
export ABS3_BUILD=${ABS3_BUILD:-$ALM_BUILD/abs3}
PY=${PY:-/root/.venv-alm/bin/python}
A=$ABS3_BUILD
R=$HERE/results/abs
ABS=$HERE/../abs3
mkdir -p "$R" "$A"
cd "$HERE"

job() {
  local out=$1; shift
  if [ -s "$out" ] && grep -q '^{' "$out"; then return 0; fi
  echo "$(date +%H:%M:%S) $(basename "$out")"
  # machine-speed probe before the job (results/probe.jsonl: a slow machine vs a slow model)
  taskset -c 0 $PY "$HERE/probe.py" "$HERE/results/probe.jsonl" "$(basename "$out")" || true
  taskset -c 0 "$@" 2> "${out%.json}.err" | grep '^{' > "$out.tmp"
  if [ -s "$out.tmp" ]; then mv "$out.tmp" "$out"; else echo "  FAILED: see ${out%.json}.err"; rm -f "$out.tmp"; fi
}

# builds (not timed; the compile uses 4 jobs and nothing else runs meanwhile)
(cd "$ABS" && $PY build_ext.py > "$A/build_ext.log" 2>&1)
[ -d "$A/w1abs/abs_model" ] || (cd "$ABS" && $PY bench/w1abs.py build "$A/w1abs" > "$A/w1abs_build.log" 2>&1)
[ -d "$A/w1small/abs_model_cy" ] || (cd "$ABS" && $PY bench/w1abs.py small-build "$A/w1small" compile --jobs 4 > "$A/w1small_build.log" 2>&1)
cp "$A/w1small/compile_stats.json" "$R/w1small_compile_stats.json" 2>/dev/null

for r in 0 2; do
  for i in 1 2 3 4 5; do     # five: the host's slow spells (results/probe.jsonl)
    job $R/w1abs_cy_r${r}_plain_$i.json $PY abs_run.py $A/w1small abs_model_cy $r plain --bind $A/w1abs
  done
  job $R/w1abs_cy_r${r}_lib_1.json $PY abs_run.py $A/w1small abs_model_cy $r lib --bind $A/w1abs
done
# the supplier alone: exported W1-ABS with Cell counters (counts), the small model (T = 48,
# two 12-loan deals) exported with counters and compiled
job $R/w1abs_ex_supplier_cells.json $PY abs_run.py $A/w1abs abs_model 0 cells --abs-only
job $R/small_ex_supplier_cells.json $PY abs_run.py $A/w1small abs_model 0 cells --abs-only
for i in 1 2 3; do
  job $R/small_cy_supplier_lib_$i.json $PY abs_run.py $A/w1small abs_model_cy 0 lib --abs-only
done
job $R/units_abs.json bash -c "$PY units_abs.py $A/w1small $A/w1abs $R/units_abs.raw.json >/dev/null && echo '{\"done\": true}'"
