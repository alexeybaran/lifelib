#!/bin/sh
# F9: stage timings of the monthly kernel, 5 processes per run, the two runs in turn.
# usage: /home/user/alm_build/quiet-run sh time_all.sh   (about 6 minutes)
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3 4 5; do
  for r in rule simple; do
    taskset -c 3 $PY breakdown.py time $r > /dev/null || exit 1
  done
done
