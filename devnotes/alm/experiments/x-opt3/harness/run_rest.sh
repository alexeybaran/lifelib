#!/bin/bash
# After the grid: concurrent decisions on threads (3.13 with the GIL, 3.14t without),
# solvers on the same LP and the integer step, hazards.  Writes results/raw/.
cd "$(dirname "$0")"
B=$HOME/alm_build/x-opt3
PY=${PY:-$B/venv313/bin/python}
PYT=${PYT:-$B/venv314t/bin/python}
PYTP=${PYTP:-$B/venv314t-pulp/bin/python}
g() { grep '^{' | cut -c1-140; }
for NM in "5000 1000" "10000 10000"; do
  for L in highs_lowlevel_m mini_m almopt_m poi_m cvxpy_m pulp_m; do $PY -W ignore bench_threads.py $L $NM 4 8 3 2>&1 | g; done
  for L in highs_lowlevel_m mini_m almopt_m pyomo_m mip_m mip_m:highs ortools_mb_m; do $PYT -W ignore bench_threads.py $L $NM 4 8 3 2>&1 | g; done
  [ -x "$PYTP" ] && $PYTP -W ignore bench_threads.py pulp_m $NM 4 8 3 2>&1 | g
done
for NM in "5000 1000" "10000 10000"; do taskset -c 0 $PY -W ignore solvers.py $NM 5 15 60 2>&1 | g; done
taskset -c 0 $PY -W ignore hazards.py 5000 1000 > ../results/raw/hazards.log 2>&1
