#!/bin/bash
# export (CPython 3.13): timing on 100 points (3 repeats) and results for parity, on core 3
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
B=/home/user/alm_build/x-prem/b313x
O=results/export.jsonl
run() { PYTHONPATH=. timeout 5000 taskset -c ${CORE:-3} $PY bench.py export $B "$@" 2>>results/export.err || echo "{\"failed\": true, \"args\": \"$*\"}"; }
: > $O
for args in "item" "ref" "calib" "calibk" "calib_item" "lockstep" "calib --variant 0" "affine --variant 0" "calib --target 1" "calib --target 2" "cells" "book --variant 0" "book_affine --variant 0"; do
  run $args --n 100 --repeats 3 --results >> $O
done
run calibc --n 20 --repeats 3 --results >> $O
