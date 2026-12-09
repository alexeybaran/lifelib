#!/bin/sh
# F5 timings under the lock: paths given as arguments (default 1 2), runs 0 and 2, 3 repeats:
# replay m1 / replay py (loop protocol of f2) and strategy py (with decisions).
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3; do
  for s in ${@:-1 2}; do
    for r in 0 2; do
      taskset -c 3 $PY paths_run.py time $s $r m1 replay || exit 1
      taskset -c 3 $PY paths_run.py time $s $r py replay || exit 1
      taskset -c 3 $PY paths_run.py time $s $r py strategy || exit 1
    done
  done
done
