#!/bin/bash
# The X-ABS measurement matrix (fresh process per configuration; results appended to $OUT).
# Single-thread runs pinned to core 0 (taskset); multi-worker runs on 3.14t unpinned.
set -u
cd "$(dirname "$0")"
OUT=${OUT:-results/bench_a.jsonl}
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
one() { taskset -c 0 $PY313 bench.py "$@" >> $OUT 2>> results/bench.err || echo "FAILED: $*" >> results/bench.err; }
ft()  { $PY314 bench.py "$@" >> $OUT 2>> results/bench.err || echo "FAILED 314t: $*" >> results/bench.err; }
ft1() { taskset -c 0 $PY314 bench.py "$@" >> $OUT 2>> results/bench.err || echo "FAILED 314t: $*" >> results/bench.err; }
echo "start $(date -Is) $(uptime)" >> results/bench.err
# Re-run of every representation-(a) row (and the nested kernel 30-date run) after the
# dense-Mkt / per-date state hand-off / tuned output keys changes; results go to bench_a.jsonl.
echo "start $(date -Is) $(uptime)" >> results/bench.err
for n in 100 1000 10000; do one a compiled $n act; done
one a export 100 act; one a export 1000 act --repeats 3; one a live 100 act --repeats 3
one a compiled 10000 wf
one a compiled 10000 cond --date 0; one a compiled 10000 cond --date 25
one a compiled 10000 cond --date 25 --alive-at 300
one a compiled 10000 cond6 --date 0; one a compiled 10000 cond6 --date 0 --nested 1
for d in 0 5; do one a compiled 10000 w6 --date $d; one a compiled 10000 w6 --date $d --nested 1; done
one a compiled 10000 w6full --date 5 --repeats 3
one a compiled 10000 dates --repeats 3; one a compiled 10000 dates --repeats 3 --nested 1
one c compiled 10000 dates --repeats 3 --nested 1
ft1 a compiled 10000 act --workers 1
for w in 1 2 4; do ft a compiled 10000 act --workers $w; done
for w in 1 4; do for nst in 0 1; do ft a compiled 10000 w6 --date 0 --workers $w --nested $nst; ft a compiled 10000 w6 --date 5 --workers $w --nested $nst; done; done
ft a compiled 10000 dates --workers 4 --repeats 3; ft a compiled 10000 dates --workers 4 --repeats 3 --nested 1
for what in act w6 dates; do one a compiled 10000 $what --mem; done
ft a compiled 10000 dates --workers 4 --mem
one c compiled 10000 dates --nested 1 --mem
one a compiled 10000 act --revolve 24; one a compiled 10000 w6 --date 5 --revolve 24 --repeats 3; one a compiled 10000 w6 --date 1 --revolve 24 --repeats 3
one a compiled 10000 act --grouped; one a compiled 10000 act --banded; one a compiled 10000 act --banded --grouped
echo "end $(date -Is) $(uptime)" >> results/bench.err
