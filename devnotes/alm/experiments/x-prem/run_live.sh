#!/bin/bash
# live modelx: correctness, evaluations and retention on 3 points (live is ~0.1-0.4 s a projection)
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
OUT=results/live.jsonl
: > $OUT
for s in item ref calib calibk calibc lockstep cells book affine calib_lambda calib_object calib_item; do
  PYTHONPATH=. timeout 3000 taskset -c 0 $PY bench.py live none $s --n 3 --results >> $OUT 2>>results/live.err || echo "{\"shape\": \"$s\", \"failed\": true}" >> $OUT
done
for s in item calib_bound; do
  PYTHONPATH=. timeout 3000 taskset -c 0 $PY bench.py live none $s --n 3 --retain --results >> $OUT 2>>results/live.err || echo "{\"shape\": \"$s\", \"failed\": true}" >> $OUT
done
PYTHONPATH=. timeout 3000 taskset -c 0 $PY bench.py live none affine --variant 0 --n 3 --results >> $OUT 2>>results/live.err
PYTHONPATH=. timeout 3000 taskset -c 0 $PY bench.py live none calib --target 1 --n 2 --results >> $OUT 2>>results/live.err
PYTHONPATH=. timeout 3000 taskset -c 0 $PY bench.py live none book_affine --variant 0 --n 3 --results >> $OUT 2>>results/live.err
