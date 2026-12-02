#!/bin/bash
# X-OPT headline numbers in < ~10 minutes on an idle 4-core machine.
#   PY=/path/to/python ./rerun.sh        (default: ~/alm_build/x-opt/venv/bin/python)
# Environment (see REPORT.md): CPython 3.13, numpy, scipy, highspy 1.16, osqp, modelx (owner's
# branch claude/lifelib-asset-alm-library-s3l80l), pytest.  Writes results/rerun_<stamp>/.
set -e
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt/venv/bin/python}
OUT=results/rerun_$(date +%Y%m%d_%H%M%S)
mkdir -p $OUT
export XOPT_RAW=$PWD/$OUT
uptime > $OUT/uptime.txt
$PY -c "import numpy, scipy, highspy, osqp, modelx, platform; from importlib.metadata import version as v; print(platform.python_version(), *[(p, v(p)) for p in ('numpy','scipy','highspy','osqp','modelx','modelx-cython')])" > $OUT/versions.txt 2>&1
echo "== tests"; $PY -m pytest -q tests 2>&1 | tail -3 | tee $OUT/pytest.txt
f() { taskset -c 0 $PY "$@" 2>&1 | grep -v "^Running\|^Includes" | cut -c1-160; }
echo "== decision phases"
for NM in "1000 1000" "5000 1000" "5000 10000" "10000 10000"; do
  f bench/bench_decision.py $NM 2 12 5 simplex 0 unit
done
f bench/bench_decision.py 5000 10000 2 12 5 simplex 300 bucket
f bench/bench_decision.py 10000 10000 2 12 5 simplex 300 bucket
echo "== comparisons"
for S in solvers warm rules decompose; do f bench/bench_compare.py $S 5000 10000; done
XOPT_SELECT_K="20" f bench/bench_compare.py select 5000 1000
f bench/bench_stability.py 5000 1000
echo "== portfolio runs"
f bench/bench_portfolio.py 5000 1000 lp unit 0 1
f bench/bench_portfolio.py 5000 10000 lp bucket 300 1
f bench/bench_portfolio.py 5000 1000 rule unit 0 1
uptime >> $OUT/uptime.txt
$PY bench/summarize.py $OUT > $OUT/summary.md
echo "summary: $OUT/summary.md"
