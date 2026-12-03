#!/usr/bin/env bash
# Milestone I: the integrated prototype from one command (4 cores, 16 GB; about 1.5 hours cold).
#
#   1. core: kernels, the one compiled model (small sample, ranges declared to 600 months),
#      W1 export, tests, live == exported == compiled, W1 projection (rule and LP), W1 trading
#      (the core's rerun is run with --full unless --quick is given: rule only, no trading);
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
# The core's builds under ~/alm_build/core1 are reused when present and are NOT named by a
# source hash (Bermuda's and ABS's are): after changing the core, remove that folder.
# Exit status: non-zero if any section failed; the failed sections are named at the end.
# usage: bash rerun.sh [--quick]
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
[ -n "${MXCY:-}" ] && export PYTHONPATH="$MXCY${PYTHONPATH:+:$PYTHONPATH}"
PY=~/.venv-alm/bin/python; PYT=~/.venv-alm-ft/bin/python
B=~/alm_build/core1; mkdir -p "$B"
T0=$(date +%s)
FAILED=""
fail() { FAILED="$FAILED $1"; echo "!!!! FAILED: $1"; }
MODE=--full; [ "${1:-}" = "--quick" ] && MODE=""
$PY -c 'import modelx, modelx_cython, numpy, scipy, highspy, Cython' || { echo 'requirements missing (see header)'; exit 2; }

echo "#### 1. core"
cd "$HERE/core"
[ -d "$B/pkg/almcore" ]        || $PY build_ext.py > "$B/build_ext.log" 2>&1 || fail "core build: build_ext.py"
[ -d "$B/pkg314t/almcore" ]    || $PYT build_ext.py "$B/pkg314t" > "$B/build_ext_ft.log" 2>&1 || fail "core build: build_ext.py"
[ -d "$B/small/core_model_cy" ] || $PY bench/parity.py build "$B/small" > "$B/small.log" 2>&1 || fail "core build: bench/parity.py"
[ -d "$B/w1" ]                 || $PY bench/w1_build.py "$B/w1" > "$B/w1.log" 2>&1 || fail "core build: bench/w1_build.py"
[ -d "$B/cohorts" ]            || $PY bench/cohorts.py build "$B/cohorts" > "$B/cohorts.log" 2>&1 || fail "core build: bench/cohorts.py"
[ -d "$B/par" ]                || $PY bench/parallel.py build "$B/par" 600 5000 > "$B/par.log" 2>&1 || fail "core build: bench/parallel.py"
[ -d "$B/par240" ]             || $PY bench/parallel.py build "$B/par240" 240 2000 > "$B/par240.log" 2>&1 || fail "core build: bench/parallel.py"
bash rerun.sh $MODE || fail "core rerun"
$PY -m pytest -q -p no:cacheprovider tests/test_almcore.py tests/test_mandate.py tests/test_model.py tests/test_live.py > "$B/tests_gate.log" 2>&1 || fail "core tests (see $B/tests_gate.log)"
$PY -m pytest -q -p no:cacheprovider tests/test_supplier_contract.py tests/test_compiled_flow.py 2>&1 | tail -1; [ "${PIPESTATUS[0]}" = 0 ] || fail "supplier / compiled-flow tests"

echo "#### 2. a user-written strategy"
$PY examples/user_strategy.py || fail "user strategy example"

echo "#### 3. Bermuda SBA, nine paths at W1 size"
bash "$HERE/core/frameworks/bermuda/rerun.sh" || fail "Bermuda"

echo "#### 4. ABS on the core"
bash "$HERE/abs3/rerun.sh" || fail "ABS"

echo "#### done in $(( $(date +%s) - T0 )) s"
[ -z "$FAILED" ] && { echo "#### all sections passed"; exit 0; }
echo "#### FAILED:$FAILED"; exit 1
