#!/bin/bash
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt/venv/bin/python}
f() { taskset -c 0 $PY "$@" 2>&1 | grep -v "^Running\|^Includes" | cut -c1-300; }
for M in 1000 10000; do
  for S in solvers warm rules qp select; do f bench_compare.py $S 5000 $M; done
done
f bench_compare.py decompose 5000 1000
f bench_compare.py decompose 5000 10000
f bench_stability.py 5000 1000
f bench_stability.py 5000 10000
