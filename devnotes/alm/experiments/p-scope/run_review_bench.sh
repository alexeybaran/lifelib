#!/bin/sh
# Hot-path cost after the review fixes (F6): the reviewer's r08/r08b on the base commit 990d585
# and on this branch, alternated, under quiet-run, pinned to one core.
R=/home/user/lifelib/devnotes/alm/reviews/p-scope-repro
PY=/home/user/alm_build/p-scope/venv/bin/python
OUT=/home/user/lifelib/devnotes/alm/experiments/p-scope/results/review_bench.jsonl
BASE=/home/user/alm_build/p-scope-review/base
PATCHED=/home/user/alm_build/p-scope/modelx
/home/user/alm_build/quiet-run sh -c "
  rm -f $OUT
  for r in 1 2 3 4; do
    for b in $BASE $PATCHED; do
      PYTHONPATH=\$b taskset -c 1 $PY $R/r08_bench.py >> $OUT
      PYTHONPATH=\$b taskset -c 1 $PY $R/r08b_bench_collect.py >> $OUT
    done
  done"
