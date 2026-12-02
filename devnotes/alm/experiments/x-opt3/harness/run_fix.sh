#!/bin/bash
# Re-runs after two candidate fixes (cvxpy DPP: limit constants as parameters; PyOptInterface
# update: right-hand sides as fixed columns).
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt3/venv313/bin/python}
for NM in "5000 1000" "10000 10000"; do
  for L in cvxpy_m:dpp poi_m:update; do taskset -c 0 $PY -W ignore bench_seq.py $L $NM 50 2>&1 | grep '^{' | cut -c1-160; done
done
