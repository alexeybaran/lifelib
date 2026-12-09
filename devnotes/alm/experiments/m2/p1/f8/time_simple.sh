#!/bin/sh
# F8: simple policy, first run + 4 repeats per process (py / table hosts), then the simple
# trial sequence (table host); 5 processes per configuration, configurations in turn.
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3 4 5; do
  for h in py table; do
    taskset -c 3 $PY simple_run.py time $h 4 || exit 1
  done
  taskset -c 3 $PY simple_run.py seq table || exit 1
done
