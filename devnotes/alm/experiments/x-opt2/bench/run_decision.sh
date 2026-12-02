#!/bin/bash
# Decision grid (fresh process per configuration, core 0).
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt2/venv/bin/python}
REPS=${REPS:-7}
f() { taskset -c 0 $PY bench_decision.py "$@" 2>&1 | grep '^{' | cut -c1-160; }
for NM in "1000 1000" "5000 1000" "5000 10000" "10000 10000" "10000 100000"; do
  for K in 0 300; do
    for G in group unit; do f $NM $K $G default $REPS; done
  done
done
for O in primal devex dantzig presolve ipm; do
  f 10000 10000 300 group $O $REPS
  f 10000 10000 0 unit $O $REPS
done
f 10000 100000 300 group devex $REPS
