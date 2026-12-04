#!/usr/bin/env bash
# Every measurement behind REPORT.md, one heavy job at a time, one core (taskset -c 0), each
# in a fresh process.  Resumable: a job whose output file exists and holds a JSON line is
# skipped (the container may restart).  Outputs: results/<group>/<name>.json (one JSON line).
#
# usage: bash measure.sh [core|abs|all]      (default all)
# needs: the builds of rerun.sh's first part (kernels, the one compiled model, the exports)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
export HOME=/root
export PYTHONPATH=${PYTHONPATH:-/home/user/alm_build/review-plat1}
export ALM_BUILD=${ALM_BUILD:-/root/alm_build/perf}
export ALM_COMPILED=${ALM_COMPILED:-$ALM_BUILD/small}
PY=${PY:-/root/.venv-alm/bin/python}
B=$ALM_BUILD
R=$HERE/results
cd "$HERE"
WHAT=${1:-all}

job() {   # job OUT CMD...: run CMD on core 0 unless OUT already holds a JSON line
  local out=$1; shift
  mkdir -p "$(dirname "$out")"
  if [ -s "$out" ] && grep -q '^{' "$out"; then return 0; fi
  echo "$(date +%H:%M:%S) $(basename "$out")"
  # machine-speed probe before the job (results/probe.jsonl: a slow machine vs a slow model)
  taskset -c 0 $PY "$HERE/probe.py" "$HERE/results/probe.jsonl" "$(basename "$out")" || true
  taskset -c 0 "$@" 2> "${out%.json}.err" | grep '^{' > "$out.tmp"
  if [ -s "$out.tmp" ]; then mv "$out.tmp" "$out"; else echo "  FAILED: see ${out%.json}.err"; rm -f "$out.tmp"; fi
}

if [ "$WHAT" = core ] || [ "$WHAT" = all ]; then
  # -- the instrumentation's own cost, the modelx machinery on a tiny model
  for i in 1 2 3; do job $R/units/wrapper_$i.json $PY units_cells.py wrapper; done
  [ -d $B/tiny/tiny_model_cy ] || $PY units_cells.py build $B/tiny > $R/units/tiny_build.json 2>/dev/null
  for i in 1 2 3; do
    job $R/units/tiny_exported_$i.json $PY units_cells.py run $B/tiny tiny_model
    job $R/units/tiny_compiled_$i.json $PY units_cells.py run $B/tiny tiny_model_cy
  done
  # -- W1 (1): runs 0 (rule) and 2 (LP), compiled and exported
  for r in 0 2; do
    for i in 1 2 3; do
      job $R/full/w1_cy_r${r}_plain_$i.json $PY full_run.py $B/w1 core_model_cy $r plain
      job $R/full/w1_cy_r${r}_lib_$i.json $PY full_run.py $B/w1 core_model_cy $r lib
      job $R/full/w1_ex_r${r}_plain_$i.json $PY full_run.py $B/w1 core_model $r plain
    done
    job $R/full/w1_ex_r${r}_cells_1.json $PY full_run.py $B/w1 core_model $r cells
  done
  # -- the Bermuda trial proxy (2): run 16 after run 15 on the same path
  for i in 1 2 3; do
    job $R/full/trial_cy_plain_$i.json $PY full_run.py $B/trial core_model_cy 15,16 plain
    job $R/full/trial_cy_lib_$i.json $PY full_run.py $B/trial core_model_cy 15,16 lib
  done
  job $R/full/trial_ex_cells_1.json $PY full_run.py $B/trial core_model 15,16 cells
  # -- other sizes (scaling law): N opening packages, T months
  for s in n2500_t600 n5000_t240 n1000_t120; do
    for r in 0 2; do
      for i in 1 2 3; do
        job $R/sizes/${s}_cy_r${r}_plain_$i.json $PY full_run.py $B/w1_$s core_model_cy $r plain
      done
      job $R/sizes/${s}_cy_r${r}_lib_1.json $PY full_run.py $B/w1_$s core_model_cy $r lib
      job $R/sizes/${s}_ex_r${r}_cells_1.json $PY full_run.py $B/w1_$s core_model $r cells
      job $R/sizes/${s}_ex_r${r}_plain_1.json $PY full_run.py $B/w1_$s core_model $r plain
    done
  done
  # -- unit costs of the library (direct calls) and of the liabilities
  job $R/units/lib_w1.json bash -c "$PY units_lib.py $B/w1 $R/units/lib_w1.raw.json --cap 300 >/dev/null && echo '{\"done\": true}'"
  # two more repeats in fresh processes (the host has slow spells of seconds: the minimum per
  # point over the three runs is kept by attribute.py)
  for i in 2 3; do
    job $R/units/lib_w1_rep$i.json bash -c "$PY units_lib.py $B/w1 $R/units/lib_w1_rep$i.raw.json --cap 300 >/dev/null && echo '{\"done\": true}'"
  done
  for i in 1 2 3; do
    job $R/units/liab_cy_$i.json $PY units_liab.py time $B/w1 core_model_cy
  done
  job $R/units/liab_ex_1.json $PY units_liab.py time $B/w1 core_model
  for s in n5000_t240 n1000_t120; do
    job $R/units/liab_${s}_cy_1.json $PY units_liab.py time $B/w1_$s core_model_cy
    job $R/units/liab_${s}_ex_1.json $PY units_liab.py time $B/w1_$s core_model
  done
  job $R/units/liab_count.json $PY units_liab.py count $B/w1
  # -- the read-back's Cells (month_row after the run) by direct calls at sample months
  for r in 0 2; do
    for i in 1 2 3; do
      job $R/units/readback_cy_r${r}_$i.json $PY units_readback.py $B/w1 core_model_cy $r
    done
    job $R/units/readback_ex_r${r}_1.json $PY units_readback.py $B/w1 core_model $r
  done
  # -- the cyclic garbage collector's seconds per phase (no wrappers; gc callbacks only)
  for r in 0 2; do
    for i in 1 2; do
      job $R/full/w1_cy_r${r}_gc_$i.json $PY full_run.py $B/w1 core_model_cy $r gc
    done
    job $R/full/w1_ex_r${r}_gc_1.json $PY full_run.py $B/w1 core_model $r gc
  done
  job $R/full/trial_cy_gc_1.json $PY full_run.py $B/trial core_model_cy 15,16 gc
  job $R/sizes/n1000_t120_cy_r0_gc_1.json $PY full_run.py $B/w1_n1000_t120 core_model_cy 0 gc
  # -- hot loop against flushed CPU caches (the bracket of a small call's in-run cost)
  job $R/units/cold_w1.json $PY units_cold.py $B/w1 $R/units/cold_w1.raw.json
  # -- the compile of the one compiled model (built by rerun.sh; its record)
  [ -s $R/units/small_compile_stats.json ] || cp "$B/small/compile_stats.json" $R/units/small_compile_stats.json 2>/dev/null || true
fi

if [ "$WHAT" = abs ] || [ "$WHAT" = all ]; then
  bash "$HERE/measure_abs.sh"
fi
