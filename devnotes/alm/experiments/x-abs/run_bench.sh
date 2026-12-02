#!/bin/bash
# The X-ABS measurement matrix (fresh process per configuration; results appended to $OUT).
# Single-thread runs pinned to core 0 (taskset); multi-worker runs on 3.14t unpinned.
set -u
cd "$(dirname "$0")"
OUT=${OUT:-results/bench_v1.jsonl}
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
one() { taskset -c 0 $PY313 bench.py "$@" >> $OUT 2>> results/bench.err || echo "FAILED: $*" >> results/bench.err; }
ft()  { $PY314 bench.py "$@" >> $OUT 2>> results/bench.err || echo "FAILED 314t: $*" >> results/bench.err; }
ft1() { taskset -c 0 $PY314 bench.py "$@" >> $OUT 2>> results/bench.err || echo "FAILED 314t: $*" >> results/bench.err; }
echo "start $(date -Is) $(uptime)" >> results/bench.err
# A. loans on the path view: representation x size x runtime
for rep in a b c; do for n in 100 1000 10000; do one $rep compiled $n act; done; done
for rep in b c; do for n in 100 1000 10000; do one $rep export $n act; one $rep live $n act --repeats 3; done; done
one a export 100 act; one a export 1000 act --repeats 3; one a export 10000 act --repeats 2
one a live 100 act --repeats 3; one a live 1000 act --repeats 1
# B. waterfall alone
one a compiled 10000 wf; one a export 10000 wf --repeats 3; one c live 1000 wf --repeats 3
# C. one conditional view; dead items (date 25 = month 300: full pool vs loans alive there)
for rep in a b c; do one $rep compiled 10000 cond --date 0; one $rep compiled 10000 cond --date 25; done
one a compiled 10000 cond --date 25 --alive-at 300
one c compiled 10000 cond --date 25 --alive-at 300
one b compiled 10000 cond --date 25 --alive-at 300
# C2. the six loan views of a date: views -> loans -> months vs loans -> views -> months
for rep in a b c; do one $rep compiled 10000 cond6 --date 0; done
for rep in a c; do one $rep compiled 10000 cond6 --date 0 --nested 1; done
# D. W6: one valuation date, base + 5 key rates + spread, all tranches
for rep in a b c; do for d in 0 5; do one $rep compiled 10000 w6 --date $d; done; one $rep compiled 10000 w6full --date 5 --repeats 3; done
for rep in a c; do for d in 0 5; do one $rep compiled 10000 w6 --date $d --nested 1; done; done
# D2. kernel alone: six views, nested, and in 4 threads (3.13 GIL; 3.14t)
taskset -c 0 $PY313 kbench.py $HOME/alm_build/x-abs/kern313 10000 0 >> results/kbench.jsonl
taskset -c 0 $PY313 kbench.py $HOME/alm_build/x-abs/kern313 10000 5 >> results/kbench.jsonl
$PY314 kbench.py $HOME/alm_build/x-abs/kern314t 10000 0 >> results/kbench.jsonl
$PY314 kbench.py $HOME/alm_build/x-abs/kern314t 10000 5 >> results/kbench.jsonl
# E. 30 annual dates along the path (Val.flowbook)
for rep in c b a; do one $rep compiled 10000 dates --repeats 3; done
for rep in c a; do one $rep compiled 10000 dates --repeats 3 --nested 1; done
# F. free-threaded 3.14t, scalar Cells: 1 / 2 / 4 workers
ft1 a compiled 10000 act --workers 1
for w in 1 2 4; do ft a compiled 10000 act --workers $w; done
for w in 1 4; do ft a compiled 10000 w6 --date 0 --workers $w; ft a compiled 10000 w6 --date 5 --workers $w; done
ft a compiled 10000 dates --workers 4 --repeats 3
for w in 1 4; do ft a compiled 10000 w6 --date 0 --workers $w --nested 1; ft a compiled 10000 w6 --date 5 --workers $w --nested 1; done
ft a compiled 10000 dates --workers 4 --repeats 3 --nested 1
# G. memory (one run per fresh process)
for rep in a b c; do for what in act w6 dates; do one $rep compiled 10000 $what --mem; done; done
ft a compiled 10000 dates --workers 4 --mem
one a export 1000 act --mem; one a live 1000 act --mem
# H. revolving pool: 24 purchase months x 50 templates on the 10,000-loan pool
for rep in a b c; do one $rep compiled 10000 act --revolve 24; one $rep compiled 10000 w6 --date 5 --revolve 24 --repeats 3; done
for rep in a b c; do one $rep compiled 10000 w6 --date 1 --revolve 24 --repeats 3; done
# I. exact grouping
one a compiled 10000 act --grouped; one a compiled 10000 act --banded; one a compiled 10000 act --banded --grouped
one c compiled 10000 act --banded --grouped; one b compiled 10000 act --banded --grouped
echo "end $(date -Is) $(uptime)" >> results/bench.err
