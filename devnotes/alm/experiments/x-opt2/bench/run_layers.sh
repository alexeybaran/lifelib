#!/bin/bash
# Modelling-layer comparison grid (fresh process per configuration, core 0).
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt2/venv/bin/python}
PY2=${PY2:-$HOME/alm_build/x-opt2/venv-pulp2/bin/python}
REPS=${REPS:-7}
for NM in "1000 1000" "5000 1000" "5000 10000" "10000 10000"; do
  for L in layer layer-unit highspy linopy pulp; do
    taskset -c 0 $PY -W ignore bench_layers.py $L $NM $REPS 2>&1 | grep '^{' | cut -c1-200
  done
  [ -x "$PY2" ] && taskset -c 0 $PY2 -W ignore bench_layers.py pulp2 $NM $REPS 2>&1 | grep '^{' | cut -c1-200
done
