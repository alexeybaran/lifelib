#!/bin/bash
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt/venv/bin/python}
f() { taskset -c 0 $PY "$@" 2>&1 | grep -v "^Running\|^Includes" | cut -c1-300; }
f bench_portfolio.py 5000 1000 lp unit 0 1
f bench_portfolio.py 5000 10000 lp unit 0 1
f bench_portfolio.py 5000 10000 lp bucket 300 1
f bench_portfolio.py 5000 1000 lp bucket 300 1
f bench_portfolio.py 5000 1000 rule unit 0 1
f bench_portfolio.py 10000 10000 lp bucket 300 1
f bench_portfolio.py 1000 100 lp unit 0 1
