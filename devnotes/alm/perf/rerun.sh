#!/usr/bin/env bash
# The run-time attribution end to end: builds (outside the repository, under $ALM_BUILD), the
# measurements (one heavy job at a time, one core, fresh process each; resumable), the
# attribution (results/attribution.json, results/tables.md).
#
# usage: bash devnotes/alm/perf/rerun.sh            (about 1.5 hours on 4 cores, 15 GB)
# needs: python /root/.venv-alm/bin/python (CPython 3.13, the core's requirements), PYTHONPATH
#        at the modelx-cython dbca747 checkout, HOME=/root
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
CORE=$HERE/../core
export HOME=${HOME:-/root}
export PYTHONPATH=${PYTHONPATH:-/home/user/alm_build/review-plat1}
export ALM_BUILD=${ALM_BUILD:-/root/alm_build/perf}
export ALM_COMPILED=${ALM_COMPILED:-$ALM_BUILD/small}
PY=${PY:-/root/.venv-alm/bin/python}
B=$ALM_BUILD
mkdir -p "$B"

echo "== builds (not timed)"
# the core's kernels (Cython) into $ALM_BUILD/pkg
[ -d "$B/pkg/almcore" ] || (cd "$CORE" && $PY build_ext.py > "$B/build_ext.log" 2>&1)
# THE compiled model: the T = 36 parity model, ranges declared to 600 months (~4 min)
[ -d "$B/small/core_model_cy" ] || (cd "$CORE" && $PY bench/parity.py build "$B/small" > "$B/small_build.log" 2>&1)
# exports (inputs bound to the compiled model at load): W1, the Bermuda trial proxy (runs 15,
# 16), W1 at three other sizes (opening packages N, months T)
[ -d "$B/w1/core_model" ] || (cd "$CORE" && $PY bench/w1_build.py "$B/w1" > "$B/w1_build.log" 2>&1)
[ -d "$B/trial/core_model" ] || (cd "$CORE" && $PY bench/perf_trial.py build "$B/trial" > "$B/trial_build.log" 2>&1)
for s in "2500 600" "5000 240" "1000 120"; do
  set -- $s
  [ -d "$B/w1_n$1_t$2/core_model" ] || $PY "$HERE/sizes.py" build "$B/w1_n$1_t$2" $1 $2 > "$B/sizes_$1_$2.log" 2>&1
done
# the tiny model of the modelx machinery (export + compile, ~10 s)
mkdir -p "$HERE/results/units"
[ -d "$B/tiny/tiny_model_cy" ] || $PY "$HERE/units_cells.py" build "$B/tiny" > "$HERE/results/units/tiny_build.json" 2>/dev/null

echo "== measurements: the core (W1, trial, sizes, unit costs)"
bash "$HERE/measure.sh" core
echo "== measurements: W1 with ABS (builds ABS-3's kernels and its compiled small model first)"
bash "$HERE/measure_abs.sh"

echo "== attribution"
(cd "$HERE" && $PY attribute.py && ATTR_MERGE=min $PY attribute.py && $PY report.py)
