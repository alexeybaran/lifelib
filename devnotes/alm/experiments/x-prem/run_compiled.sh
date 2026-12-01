#!/bin/bash
# compiled (CPython 3.13, GIL), pinned to core 0: timing (7 repeats) and full results (1 run)
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
B=/home/user/alm_build/x-prem/b313
T=results/compiled_timing.jsonl
R=results/compiled_results.jsonl
run() { PYTHONPATH=. timeout 3000 taskset -c 0 $PY bench.py compiled $B "$@" 2>>results/compiled.err || echo "{\"failed\": true, \"args\": \"$*\"}"; }
: > $T; : > $R
for s in item ref calib calibk calib_item calib_lambda calib_object calib_bound lockstep affine; do
  run $s --n 1000 --repeats 7 >> $T
done
run calibc --n 100 --repeats 7 >> $T
run calib --variant 0 --n 1000 --repeats 7 >> $T
run affine --variant 0 --n 1000 --repeats 7 >> $T
run lockstep --variant 0 --n 1000 --repeats 7 >> $T
run calib --target 1 --n 1000 --repeats 7 >> $T
run calib --target 2 --n 1000 --repeats 7 >> $T
run cells --n 1000 --repeats 7 >> $T
run cells_seq --n 1000 --repeats 7 >> $T
run cells --variant 0 --n 1000 --repeats 7 >> $T
run book --variant 0 --n 1000 --repeats 7 >> $T
run book_affine --variant 0 --n 1000 --repeats 7 >> $T
run book --n 1000 --repeats 7 >> $T
# full per-root results (for parity and verification)
for args in "calib" "calib --variant 0" "affine --variant 0" "calib --target 1" "calib --target 2" \
            "lockstep" "item" "calibk" "cells" "cells_seq" "cells --variant 0" "book --variant 0" "book_affine --variant 0" "book"; do
  run $args --n 1000 --results >> $R
done
run calibc --n 100 --results >> $R
run calib_item --n 1000 --retain --results >> $R
run item --n 1000 --retain --results >> $R
