#!/bin/bash
# X-OPT2 headline numbers in ~10 minutes on an idle 4-core machine.
#   PY=/path/to/python ./rerun.sh     (default: ~/alm_build/x-opt2/venv/bin/python)
# Environment (REPORT.md): CPython 3.13, numpy, scipy, highspy 1.16, pulp 4.3, linopy 0.10,
# Cython >= 3.3, modelx + modelx-cython (owner's branches claude/lifelib-asset-alm-library-
# s3l80l), pytest; optional ~/alm_build/x-opt2/venv-pulp2 (classic PuLP 2.9).
# Builds the decision kernel and the compiled model outside the repository
# (~/alm_build/x-opt2/), writes results/rerun_<stamp>/.
set -e
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt2/venv/bin/python}
export PY
OUT=results/rerun_$(date +%Y%m%d_%H%M%S)
mkdir -p $OUT
export XOPT2_RAW=$PWD/$OUT
uptime > $OUT/uptime.txt
$PY -c "import numpy, scipy, highspy, pulp, linopy, modelx, Cython, platform; from importlib.metadata import version as v; print(platform.python_version(), *[(p, v(p)) for p in ('numpy','scipy','highspy','pulp','linopy','xarray','Cython','modelx','modelx-cython')])" > $OUT/versions.txt 2>&1
[ -n "$(ls $HOME/alm_build/x-opt2/kernel/almopt_kernel*.so 2>/dev/null)" ] || $PY build_kernel.py
echo "== tests"; $PY -m pytest -q tests 2>&1 | tail -2 | tee $OUT/pytest.txt
cd bench
f() { taskset -c 0 $PY -W ignore "$@" 2>&1 | grep '^{' | cut -c1-150; }
echo "== modelling layers (5,000 held, 10,000 candidates)"
for L in layer highspy linopy pulp; do f bench_layers.py $L 5000 10000 3; done
[ -x "$HOME/alm_build/x-opt2/venv-pulp2/bin/python" ] && \
  taskset -c 0 $HOME/alm_build/x-opt2/venv-pulp2/bin/python -W ignore bench_layers.py pulp2 5000 10000 3 2>&1 | grep '^{' | cut -c1-150
echo "== decisions"
f bench_decision.py 5000 1000 300 group default 5
f bench_decision.py 10000 10000 300 group default 5
f bench_decision.py 10000 10000 0 unit default 5
f bench_decision.py 10000 100000 300 group default 5
echo "== what is left: basis reuse, parallel decisions, pre-screening"
f bench_extra.py warm 10000 10000 3
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 taskset -c 0-3 $PY bench_extra.py parallel 10000 10000 3 2>&1 | grep '^{' | cut -c1-150
f bench_extra.py prescreen 10000 100000 3
echo "== rule versus LP"
f bench_rules.py 5000 10000 0.06 5
echo "== portfolio runs (live)"
f bench_portfolio.py 5000 10000 lp group 300 1
f bench_portfolio.py 5000 10000 rule group 0 1 priority
f bench_portfolio.py 10000 100000 lp group 300 1 priority 0
echo "== runtimes: live, exported, compiled (1,000 / 1,000)"
./run_runtimes.sh 1000 1000 $HOME/alm_build/x-opt2/rerun_compiled 2>&1 | tail -4
cd ..
uptime >> $OUT/uptime.txt
$PY bench/summarize.py $OUT > $OUT/summary.md
echo "summary: $OUT/summary.md"
