#!/bin/bash
# X-OPT4: tests and headline numbers in under ~10 minutes on an idle 4-core machine.
#   PY=... PYT=... ./rerun.sh
# Environment (REPORT.md): uv venvs with CPython 3.13 (PY) and free-threaded 3.14t (PYT):
# numpy, scipy, highspy, pytest, pytest-cov, Cython>=3.3, setuptools, pulp; modelx and
# modelx-cython (owner's branches claude/lifelib-asset-alm-library-s3l80l) in PY.
# Builds the decision kernel outside the repository (~/alm_build/x-opt4/kernel*), records the
# projection sequence once (~/alm_build/x-opt4/seq_5000_1000.pkl), writes results/rerun_<stamp>/.
set -e
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt4/venv313/bin/python}
PYT=${PYT:-$HOME/alm_build/x-opt4/venv314t/bin/python}
OUT=results/rerun_$(date +%Y%m%d_%H%M%S)
mkdir -p $OUT
export XOPT4_RAW=$PWD/$OUT
uptime > $OUT/uptime.txt
$PY -c "import numpy, scipy, highspy, platform; from importlib.metadata import version as v; print(platform.python_version(), *[(p, v(p)) for p in ('numpy','scipy','highspy','pulp','Cython','modelx')])" > $OUT/versions.txt 2>&1
$PYT -c "import sys, numpy, scipy, highspy, platform; print(platform.python_version(), 'GIL', sys._is_gil_enabled(), numpy.__version__, scipy.__version__)" >> $OUT/versions.txt 2>&1
[ -n "$(ls $HOME/alm_build/x-opt4/kernel/almopt_kernel*.so 2>/dev/null)" ] || $PY build_kernel.py
[ -n "$(ls $HOME/alm_build/x-opt4/kernel314t/almopt_kernel*.so 2>/dev/null)" ] || $PYT build_kernel.py $HOME/alm_build/x-opt4/kernel314t
echo "== tests (with coverage of the layer)"
ALMOPT_SKIP_SPEED=1 $PY -m pytest -q tests --cov=almopt --cov-report=term 2>&1 | grep -E "almopt/(index|expr|model|lp|solve|pricing|repair|session|text)|passed|failed" | tee $OUT/pytest.txt
echo "== speed guard: new layer vs X-OPT2's, back to back in one process (fails if > 10% slower)"
taskset -c 0 $PY -m pytest -q -s tests/test_speed_guard.py 2>&1 | grep -E "ratio|passed|failed" | tee $OUT/speed_guard.txt
cd bench
f() { taskset -c 0 $PY -W ignore "$@" > /dev/null 2>&1 || echo "FAILED $*"; }
[ -f $HOME/alm_build/x-opt4/seq_5000_1000.pkl ] || $PY record_seq.py 5000 1000 > /dev/null 2>&1
echo "== one decision: both layers in alternating fresh processes; the rule"
f bench_ab.py 5000 1000 0 3          # alternating fresh processes, both layers
f bench_ab.py 10000 10000 300 2
f bench_decision.py 5000 1000 0 new 7 rule
echo "== sequences of 50 decisions (5,000 / 1,000)"
for q in trials proj; do for m in cold:0 warm:0; do f bench_seq.py $q 5000 1000 ${m%:*} ${m#*:} 5; done; done
f bench_seq.py shock 10000 10000 cold 300 3
f bench_seq.py shock 10000 10000 warm 300 3
echo "== parametric path (funding trials) and inner-loop policies (5,000 / 1,000, 3 trials)"
f bench_seq.py trials 5000 1000 param 0 5
for pol in optimiser rule first_of_trial; do f bench_policy.py 5000 1000 $pol fast 3; done
f bench_policy.py 5000 1000 optimiser exact 3
echo "== workers on free-threaded 3.14t (8 decisions)"
ALMOPT_KERNEL=$HOME/alm_build/x-opt4/kernel314t taskset -c 0-3 $PYT -W ignore bench_threads.py 5000 1000 decide 8 3 > /dev/null 2>&1 || echo FAILED threads
ALMOPT_KERNEL=$HOME/alm_build/x-opt4/kernel314t taskset -c 0-3 $PYT -W ignore bench_threads.py 10000 10000 decide 8 3 > /dev/null 2>&1 || echo FAILED threads
cd ..
uptime >> $OUT/uptime.txt
$PY bench/summarize.py $OUT > $OUT/summary.md
echo "summary: $OUT/summary.md"
