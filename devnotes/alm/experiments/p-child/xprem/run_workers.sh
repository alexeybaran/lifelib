#!/bin/bash
# Export on free-threaded 3.14t (GIL off), 1/2/4 collect workers, 1,000 points.
# Run under /home/user/alm_build/quiet-run.
cd "$(dirname "$0")"
export PYTHONPATH=/home/user/alm_build/p-child/frozen-head:.
FT=/home/user/alm_build/p-child/venv-ft/bin/python
B=/home/user/alm_build/p-child/xprem/b313x
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)" > results/workers_load.txt
: > results/workers.jsonl
for w in 1 2 4; do
  for sh in calib calibr calibn; do
    timeout 3000 $FT bench.py export $B $sh --n 1000 --repeats 3 --workers $w --results >> results/workers.jsonl
  done
done
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)" >> results/workers_load.txt
