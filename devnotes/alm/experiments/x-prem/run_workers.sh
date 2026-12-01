#!/bin/bash
# compiled under free-threaded 3.14t, unpinned: 1/2/4 collect workers
cd "$(dirname "$0")"
PY=/home/user/.venv-alm-ft/bin/python
B=/home/user/alm_build/x-prem/b314t
O=results/workers.jsonl
run() { PYTHONPATH=. timeout 5000 $PY bench.py compiled $B "$@" 2>>results/workers.err || echo "{\"failed\": true, \"args\": \"$*\"}"; }
: > $O
for w in 1 2 4; do
  for args in "calib" "calibk" "lockstep" "book --variant 0"; do
    run $args --n 1000 --repeats 7 --workers $w >> $O
  done
  run calibc --n 100 --repeats 3 --workers $w >> $O
done
run calib --n 1000 --workers 4 --results >> $O
