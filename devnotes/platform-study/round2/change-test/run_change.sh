#!/bin/bash
# Round 2 change test: time from the edited model source to a verified result, on the Julia route (Python formulas
# translated by sec/py2jl2.py) and on the incumbent (modelx-cython build). Usage: run_change.sh   (after apply_change.py)
R=/root/alm_build/platform-review; R2=/root/alm_build/platform-review2; HERE=$(cd "$(dirname "$0")" && pwd); C=$R2/change
export JULIA_DEPOT_PATH=$R/julia/depot PYTHONDONTWRITEBYTECODE=1; J=$R/julia/julia-1.13.4/bin/julia; PY=/root/.venv-alm/bin/python
t() { local s=$(date +%s.%N); "$@" > $C/last.out 2>&1; local rc=$?; local e=$(date +%s.%N); echo "  $(echo "$e - $s" | bc) s (exit $rc)"; tail -${TAILN:-2} $C/last.out | cut -c1-330 | sed 's/^/      /'; }
echo "load average: $(cut -d' ' -f1-3 /proc/loadavg)"
echo "1 live modelx on the changed model (the reference; needed by both routes for types / tests):"; mkdir -p $C/dump; (cd $C && t $PY $HERE/../sec/dump_model.py $C/dump $C/variable_annuity/VA_US_SEC)
echo "2a Julia route: translate the changed formulas:"; TAILN=6 t python3 $HERE/../sec/py2jl2.py $C/variable_annuity/VA_US_SEC $C/dump $C/va_changed.jl
echo "2b Julia route: compile, check every cached value against live modelx, time:"; t $J -t 1 $HERE/../sec/check_model.jl $C/va_changed.jl $C/dump
echo "3a incumbent: build the changed model (export, trace, translate, C compile):"; rm -rf $C/va_cy; mkdir -p $C/va_cy; (cd $C && t $PY $HERE/build_changed.py $C/variable_annuity $C/va_cy)
echo "3b incumbent: check the changed and new cells against live modelx:"; t $PY $HERE/check_compiled.py $C/va_cy $C/dump
