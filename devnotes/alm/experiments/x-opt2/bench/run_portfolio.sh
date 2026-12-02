#!/bin/bash
# 600-month portfolio runs (live modelx), fresh process each, core 0.
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt2/venv/bin/python}
f() { taskset -c 0 $PY bench_portfolio.py "$@" 2>&1 | grep '^{' | cut -c1-160; }
f 1000 1000 lp group 300 1
f 5000 1000 lp group 300 1
f 5000 10000 lp group 300 1
f 10000 10000 lp group 300 1
f 5000 10000 lp unit 0 1
f 5000 10000 rule group 0 1 priority
f 5000 10000 rule group 0 1 pro_rata
f 10000 100000 lp group 300 1
