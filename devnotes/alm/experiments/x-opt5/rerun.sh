#!/bin/bash
# X-OPT5: tests and the measurements of REPORT.md (~5 minutes on an idle 4-core VM).
#   PY=... PYT=... PY3=... ./rerun.sh
# Environment (REPORT.md "Setup"): uv venvs under ~/alm_build/x-opt5:
#   venv313  CPython 3.13: numpy scipy highspy Cython setuptools pytest pulp(4.3.1) modelx
#   venvpulp3 CPython 3.13: numpy scipy highspy Cython pulp==3.3.0 (real PuLP, classic API;
#            Cython because the benchmark's data generator imports marketlib)
#   venv314t free-threaded 3.14t: numpy scipy highspy Cython setuptools pytest
# modelx is only needed by tests/test_modelx_mandate.py (skipped without it).
set -e
cd "$(dirname "$0")"
B=$HOME/alm_build/x-opt5
PY=${PY:-$B/venv313/bin/python}
PYT=${PYT:-$B/venv314t/bin/python}
PY3=${PY3:-$B/venvpulp3/bin/python}
OUT=results/rerun_$(date +%Y%m%d_%H%M%S)
mkdir -p $OUT
export XOPT5_RAW=$PWD/$OUT PULP3_PY=$PY3
uptime > $OUT/uptime.txt
[ -n "$(ls $B/kernel/almopt_kernel*.so 2>/dev/null)" ] || $PY build_kernel.py $B/kernel
[ -n "$(ls $B/kernel314t/almopt_kernel*.so 2>/dev/null)" ] || $PYT build_kernel.py $B/kernel314t
export ALMOPT_KERNEL=$B/kernel
echo "== tests (3.13; PuLP 3.3 runs in its own interpreter: PULP3_PY)"
ALMOPT_SKIP_SPEED=1 $PY -m pytest -q tests 2>&1 | tail -3 | tee $OUT/pytest.txt
echo "== speed guard: PuLP surface vs X-OPT4 surface, back to back (fails above 1.05)"
taskset -c 0 $PY -m pytest -q -s tests/test_speed_guard.py 2>&1 | grep -E "ratio|passed|failed" | tee $OUT/speed_guard.txt
echo "== tests on free-threaded 3.14t (no PuLP, no modelx there)"
ALMOPT_KERNEL=$B/kernel314t ALMOPT_SKIP_SPEED=1 $PYT -m pytest -q tests 2>&1 | tail -1 | tee $OUT/pytest314t.txt
cd bench
echo "== one decision: (a) X-OPT4 surface, (b) PuLP surface, (c) real PuLP 4.3.1, (d) literal text on (b)"
taskset -c 0 $PY -W ignore bench_x5.py one 5000 1000 60 | tee -a ../$OUT/one.txt
taskset -c 0 $PY -W ignore bench_x5.py one 10000 10000 20 | tee -a ../$OUT/one.txt
taskset -c 0 $PY -W ignore bench_x5.py one 10000 10000 30 300 | tee -a ../$OUT/one.txt
echo "== the same with real PuLP 3.3.0 as (c)"
taskset -c 0 $PY3 -W ignore bench_x5.py one 5000 1000 20 | tee -a ../$OUT/one_pulp3.txt
echo "== warm sequences (20 funding amounts at one date), (a) vs (b)"
for a in "5000 1000 0 30" "10000 10000 0 5" "10000 10000 300 5"; do
  taskset -c 0 $PY -W ignore bench_x5.py seq $a | tee -a ../$OUT/seq.txt; done
echo "== construct by construct (literal PuLP idiom vs fast form)"
for n in 1000 10000; do taskset -c 0 $PY -W ignore bench_constructs.py $n 5 | tee -a ../$OUT/constructs.txt; done
echo "== adoption of the problem's own expressions: skipped vs walked"
for n in "5000 1000" "10000 10000"; do taskset -c 0 $PY bench_adopt.py $n 200 | tee -a ../$OUT/adopt.txt; done
echo "== free-threaded 3.14t: (a) vs (b)"
ALMOPT_KERNEL=$B/kernel314t taskset -c 0 $PYT -W ignore bench_x5.py one 5000 1000 40 | tee -a ../$OUT/one314t.txt
cd ..
uptime >> $OUT/uptime.txt
echo "raw JSON lines: $OUT/x5_*.jsonl"
