#!/bin/bash
# X-OPT3 headline numbers in ~2 minutes on an idle 4-core machine.
#   PY=/path/to/python3.13 PYT=/path/to/python3.14t ./rerun.sh
# Environment (REPORT.md "Setup"): uv venvs under ~/alm_build/x-opt3/ -- venv313 with numpy,
# scipy, highspy, pulp, linopy, pyoptinterface, highsbox, cvxpy, ortools, pyomo, mip,
# pyscipopt, pytest, Cython, radon, coverage; venv314t (free-threaded) with what installs.
# Reads X-OPT2's generator and almopt read-only from ../x-opt2.  Writes results/rerun_<stamp>/.
set -e
cd "$(dirname "$0")"
B=$HOME/alm_build/x-opt3
PY=${PY:-$B/venv313/bin/python}
PYT=${PYT:-$B/venv314t/bin/python}
OUT=results/rerun_$(date +%Y%m%d_%H%M%S)
mkdir -p $OUT
export XOPT3_RAW=$PWD/$OUT
uptime > $OUT/uptime.txt
$PY -c "import platform; from importlib.metadata import version as v; print(platform.python_version(), *[(p, v(p)) for p in ('numpy','scipy','highspy','pulp','linopy','xarray','pyoptinterface','highsbox','cvxpy','ortools','pyomo','mip')])" > $OUT/versions.txt 2>&1
echo "== tests"; $PY -m pytest -q -p no:cacheprovider -W ignore tests 2>&1 | tail -2 | tee $OUT/pytest.txt
cd harness
f() { taskset -c 0 $PY -W ignore "$@" 2>&1 | grep '^{' | cut -c1-120; }
echo "== one decision"
for NM in "5000 1000" "10000 10000"; do
  for L in almopt_m almopt_m:pricing mini_m highs_lowlevel_m poi_m cvxpy_m linopy_m:tuned pulp_m; do
    f bench_one.py $L $NM 3; done; done
echo "== sequences (20 decisions, data changing)"
for L in almopt_m:warm mini_m poi_m:update highs_lowlevel_m:warm; do f bench_seq.py $L 10000 10000 20; done
f bench_seq.py cvxpy_m:dpp 5000 1000 20
echo "== threads (3.14t)"
[ -x "$PYT" ] && for L in mini_m highs_lowlevel_m; do $PYT -W ignore bench_threads.py $L 10000 10000 4 8 2 2>&1 | grep '^{' | cut -c1-120; done
echo "== linopy alignment, tolerances"
$PY -W ignore -c "import hazards, json; print(json.dumps(hazards.linopy_alignment())[:400])" | tee $XOPT3_RAW/linopy_alignment.txt
cd ..
uptime >> $OUT/uptime.txt
$PY harness/summarize.py $OUT > $OUT/summary.md
echo "summary: $OUT/summary.md"
