#!/bin/bash
# per-root results (not timings) on the final build b313i, for parity and verification
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
B=/home/user/alm_build/x-prem/b313i
R=results/compiled_results.jsonl
run() { PYTHONPATH=. timeout 3000 taskset -c 3 $PY bench.py compiled $B "$@" 2>>results/compiled.err || echo "{\"failed\": true, \"args\": \"$*\"}"; }
: > $R
for args in "calib" "calib --variant 0" "affine --variant 0" "calib --target 1" "calib --target 2" \
            "item" "ref" "calibk" "calib_item" "calib_lambda" "calib_object" "cells" "cells_seq" \
            "cells --variant 0" "book --variant 0" "book_affine --variant 0" "book"; do
  run $args --n 1000 --results >> $R
done
run lockstep --n 300 --results >> $R
run calibc --n 100 --results >> $R
