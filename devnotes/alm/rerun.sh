#!/usr/bin/env bash
# Milestone I: the integrated prototype from one command (4 cores, 16 GB; about 1.5 hours cold).
#
#   1. core: kernels, the one compiled model (small sample, ranges declared to 600 months),
#      W1 export, tests, live == exported == compiled, W1 projection (rule and LP), W1 trading;
#   2. a user-written strategy plugged in through the strategy interface (examples/);
#   3. Bermuda SBA best estimate over nine paths at W1 size, optimiser and rule inner strategy;
#   4. ABS: loan-level deals as a supplier of the core; tests, known answers, no look-ahead,
#      W1 with ABS under rule and LP.
# Known limitation: three compiled packages (core, Bermuda, ABS), each from a small sample.
#
# Requires: Python 3.13 venv at ~/.venv-alm (and 3.14t at ~/.venv-alm-ft for the worker run)
# with modelx (fork base cf0da32), modelx-cython at dbca747 (branch claude/alm-plat1-s3l80l),
# Cython, numpy, scipy, highspy, QuantLib, pytest.  If modelx-cython is installed at another
# commit, point MXCY at a checkout of dbca747.  Builds go to ~/alm_build, never the repository.
# usage: bash rerun.sh [--full]     (--full passes --full to the core's rerun)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
[ -n "${MXCY:-}" ] && export PYTHONPATH="$MXCY${PYTHONPATH:+:$PYTHONPATH}"
PY=~/.venv-alm/bin/python; PYT=~/.venv-alm-ft/bin/python
B=~/alm_build/core1; mkdir -p "$B"
T0=$(date +%s)

echo "#### 1. core"
cd "$HERE/core"
[ -d "$B/pkg/almcore" ]        || $PY build_ext.py > "$B/build_ext.log" 2>&1
[ -d "$B/pkg314t/almcore" ]    || $PYT build_ext.py "$B/pkg314t" > "$B/build_ext_ft.log" 2>&1
[ -d "$B/small/core_model_cy" ] || $PY bench/parity.py build "$B/small" > "$B/small.log" 2>&1
[ -d "$B/w1" ]                 || $PY bench/w1_build.py "$B/w1" > "$B/w1.log" 2>&1
[ -d "$B/cohorts" ]            || $PY bench/cohorts.py build "$B/cohorts" > "$B/cohorts.log" 2>&1
[ -d "$B/par" ]                || $PY bench/parallel.py build "$B/par" 600 5000 > "$B/par.log" 2>&1
[ -d "$B/par240" ]             || $PY bench/parallel.py build "$B/par240" 240 2000 > "$B/par240.log" 2>&1
bash rerun.sh ${1:-}
$PY -m pytest -q -p no:cacheprovider tests/test_supplier_contract.py tests/test_compiled_flow.py 2>&1 | tail -1

echo "#### 2. a user-written strategy"
$PY examples/user_strategy.py

echo "#### 3. Bermuda SBA, nine paths at W1 size"
bash "$HERE/core/frameworks/bermuda/rerun.sh"

echo "#### 4. ABS on the core"
bash "$HERE/abs3/rerun.sh"

echo "#### done in $(( $(date +%s) - T0 )) s"
