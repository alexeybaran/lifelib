#!/bin/sh
# F4 timings under the lock (one process at a time); 3 repeats each.
#   fixed: decisions and funding by fixedprop2 (pro rata); fixed-m1fund: funding by the run's
#   Milestone I rule; rule: the run's own strategy.  Hosts m1 (every row) / py (rows held).
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3; do
  for s in ${STRATS:-fixed fixed-m1fund rule}; do
    for h in m1 py; do
      taskset -c 3 $PY fp_run.py time 0 $s $h || exit 1
    done
  done
done
[ -n "$NOSCALE" ] || taskset -c 3 $PY fp_run.py scale 15
