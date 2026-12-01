#!/bin/bash
# P-SCOPE demonstration (X-SBA nine-path funding solve, 5,000 bonds, cert_kink, live modelx).
# Memory: one fresh process per row (RSS does not depend on machine load).
# Timing: under quiet-run, styles interleaved, pinned to one core.
#   PY     the prototype (worktree branch alm/p-scope)
#   PY0    the unmodified baseline modelx (/home/user/modelx), for the cost to existing models
cd "$(dirname "$0")"
PY=/home/user/alm_build/p-scope/venv/bin/python
PY0=/home/user/.venv-alm/bin/python
OUT=results
mkdir -p $OUT
what=${1:-all}

if [ "$what" = all ] || [ "$what" = memory ]; then
  for n in 5 40; do
    $PY run_demo.py memory --mode scoped --trials $n --out $OUT/memory_scoped_$n.json > /dev/null
    $PY run_demo.py memory --mode e1 --trials $n --out $OUT/memory_e1_$n.json > /dev/null
    $PY run_demo.py memory --mode e1+del --trials $n --out $OUT/memory_e1+del_$n.json > /dev/null
  done
  $PY run_demo.py memory --mode scoped-solve --method 0 --out $OUT/memory_scoped-solve_bisect.json > /dev/null
fi

if [ "$what" = all ] || [ "$what" = timing ]; then
  /home/user/alm_build/quiet-run sh -c "
    for r in 1 2 3; do
      taskset -c 0 $PY run_demo.py solve --style scoped --method 0 --out $OUT/solve_scoped_\$r.json > /dev/null
      taskset -c 0 $PY run_demo.py solve --style e1+del --method 0 --out $OUT/solve_e1+del_\$r.json > /dev/null
      taskset -c 0 $PY0 run_demo.py solve --style e1+del --method 0 --out $OUT/solve_e1+del_baseline_\$r.json > /dev/null
    done
    taskset -c 0 $PY run_demo.py bench --repeats 10 --rounds 3 --out $OUT/bench.json > /dev/null
  " 2> $OUT/quiet-run.log
fi

if [ "$what" = all ] || [ "$what" = core ]; then
  /home/user/alm_build/quiet-run sh -c "
    rm -f $OUT/core.jsonl
    for r in 1 2 3 4 5; do
      taskset -c 0 $PY bench_core.py >> $OUT/core.jsonl
      taskset -c 0 $PY0 bench_core.py >> $OUT/core.jsonl
    done
  " 2> $OUT/quiet-run-core.log
fi
$PY summarize.py
