#!/bin/sh
# F6: the table runs again after the table's second version (new-issue cohorts, cached
# gathers, shocked derivative values); 5 processes per run, in turn.
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3 4 5; do
  for r in 0 2; do
    taskset -c 3 $PY analytics.py time $r --tab > /dev/null || exit 1
  done
done
