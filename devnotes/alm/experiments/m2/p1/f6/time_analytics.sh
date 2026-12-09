#!/bin/sh
# F6: decision-time analytics by item, rule (0) and optimiser (2), without / with the per-path
# instrument table; first and repeated run per process; 5 processes per configuration, in turn.
# usage: /home/user/alm_build/quiet-run sh time_analytics.sh   (about 6 minutes)
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3 4 5; do
  for r in 0 2; do
    taskset -c 3 $PY analytics.py time $r > /dev/null || exit 1
    taskset -c 3 $PY analytics.py time $r --tab > /dev/null || exit 1
  done
done
