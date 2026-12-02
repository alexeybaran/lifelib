#!/bin/bash
# ABS-2 cost matrix (PLAN.md §1): fresh process per row; one thread pinned to core 0 (3.13);
# four threads / workers unpinned (3.14t). Repeats: 7 (rows under ~5 s), 3 (5-60 s), 1 above.
# Builds must exist: python build.py lib; python build.py model (each interpreter).
set -u
cd "$(dirname "$0")"
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
OUT=${OUT:-results/bench.jsonl}
LIB="fused tables chunked grouped"
CELLS="cells reference"
one() { echo "$(date +%T) $*" >&2; "$@" >> $OUT || echo "{\"failed\": \"$*\"}" >> $OUT; }
echo "== $(uptime)" >&2
# the library alone (no modelx): 1 thread pinned; 4 threads unpinned, 3.13 (GIL released) and 3.14t
taskset -c 0 $PY313 kbench.py 10000 --threads 1 >> results/kbench.jsonl
$PY313 kbench.py 10000 --threads 4 >> results/kbench.jsonl
$PY314 kbench.py 10000 --threads 1 >> results/kbench.jsonl
$PY314 kbench.py 10000 --threads 4 >> results/kbench.jsonl
# one thread
for n in 100 1000 10000; do
  for v in $LIB $CELLS; do
    one taskset -c 0 $PY313 bench.py $v $n path --repeats 7
    one taskset -c 0 $PY313 bench.py $v $n date --repeats 7
  done
done
for n in 100 1000; do
  for v in $LIB $CELLS; do one taskset -c 0 $PY313 bench.py $v $n dates --repeats 7; done
done
for v in $LIB; do one taskset -c 0 $PY313 bench.py $v 10000 dates --repeats 3; done
for v in $CELLS; do one taskset -c 0 $PY313 bench.py $v 10000 dates --repeats 1; done
# four threads (library) / four collect workers (Cells), free-threaded 3.14t; one thread there too
for v in $LIB; do
  for th in 1 4; do
    one $PY314 bench.py $v 10000 path --threads $th --repeats 7
    one $PY314 bench.py $v 10000 date --threads $th --repeats 7
    one $PY314 bench.py $v 10000 dates --threads $th --repeats 3
  done
done
for v in $CELLS; do
  for w in 1 4; do
    one $PY314 bench.py $v 10000 path --workers $w --repeats 3
    one $PY314 bench.py $v 10000 date --workers $w --repeats 3
  done
done
# revolving pool (24 purchase months buying 2-50 of 50 templates)
for v in fused tables reference; do
  one taskset -c 0 $PY313 bench.py $v 10000 path --revolve 24 --repeats 3
  one taskset -c 0 $PY313 bench.py $v 10000 date --date 1 --revolve 24 --repeats 3
done
# memory: one run per fresh process
for v in $LIB $CELLS; do
  for w in path date dates; do one $PY313 bench.py $v 10000 $w --mem; done
done
echo "== $(uptime)" >&2
