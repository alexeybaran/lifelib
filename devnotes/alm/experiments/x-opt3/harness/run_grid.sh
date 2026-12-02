#!/bin/bash
# The X-OPT3 grid: one decision per candidate (3 sizes, 7 repeats), sequences of 50 decisions,
# fresh process per configuration, pinned to core 0.  Writes results/raw/{one,seq}.jsonl.
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt3/venv313/bin/python}
REPS=${REPS:-7}
NDEC=${NDEC:-50}
ONE="highs_lowlevel_m scipy_m almopt_m almopt_m:pricing mini_m highspy_m pulp_m linopy_m
     linopy_m:tuned poi_m poi_m:natural cvxpy_m cvxpy_m:dpp ortools_mb_m ortools_mb_m:glop
     mathopt_m mathopt_m:highs pyomo_m pyomo_m:kernel mip_m mip_m:highs"
SEQ="highs_lowlevel_m highs_lowlevel_m:warm almopt_m almopt_m:pricing almopt_m:warm mini_m
     poi_m poi_m:update cvxpy_m cvxpy_m:dpp mathopt_m mathopt_m:glop-update pulp_m
     linopy_m:tuned pyomo_m mip_m"
f() { timeout 1800 taskset -c 0 $PY -W ignore "$@" 2>&1 | grep '^{' | cut -c1-160; }
for NM in "1000 1000" "5000 1000" "10000 10000"; do
  for L in $ONE; do f bench_one.py $L $NM $REPS; done
done
for NM in "5000 1000" "10000 10000"; do
  for L in $SEQ; do f bench_seq.py $L $NM $NDEC; done
done
