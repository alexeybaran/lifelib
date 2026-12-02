#!/bin/bash
# Decision grid: fresh process per configuration, pinned to core 0.
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt/venv/bin/python}
REPS=${REPS:-7}
for C in 2 1; do for B in 12 24; do
  [ "$C$B" = "124" ] && continue
  for N in 1000 5000 10000; do for M in 100 1000 10000; do
    taskset -c 0 $PY bench_decision.py $N $M $C $B $REPS simplex 0 unit 2>&1 | grep -v "^Running\|^Includes" | cut -c1-200
  done; done
done; done
# the levers: pricing (column generation) and bucket sell granularity, C=2 B=12
for N in 1000 5000 10000; do for M in 1000 10000; do
  taskset -c 0 $PY bench_decision.py $N $M 2 12 $REPS simplex 300 unit 2>&1 | grep -v "^Running\|^Includes" | cut -c1-200
  taskset -c 0 $PY bench_decision.py $N $M 2 12 $REPS simplex 300 bucket 2>&1 | grep -v "^Running\|^Includes" | cut -c1-200
done; done
