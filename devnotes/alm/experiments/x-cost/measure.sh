#!/bin/bash
# X-COST measurements for the report. Every timing run goes through the machine-wide lock
# (/home/user/alm_build/quiet-run), one short run (< ~3 min) per lock. Single-thread runs pinned to CPU 0.
# Needs the builds made by src/build_ext.sh, src/build_xcost.sh and build_dv01.py (see REPORT.md).
set -e
X=/home/user/lifelib/devnotes/alm/experiments/x-cost; S=$X/src; R=$X/results; B=/home/user/alm_build/x-cost
FT=/home/user/.venv-alm-ft/bin/python; G=/home/user/.venv-alm/bin/python; Q=/home/user/alm_build/quiet-run
export PYTHONPATH=$S
cd $B
WHAT=${1:-all}
log() { echo "== $(date +%T) $*"; }
if [ $WHAT = all -o $WHAT = micro ]; then
for v in ft 313; do
  PY=$FT; [ $v = 313 ] && PY=$G
  log boundary $v; $Q taskset -c 0 $PY $S/bench_boundary.py xcost-$v ext-$v $R/boundary_$v.json 1000000 9
  log kernel $v;   $Q taskset -c 0 $PY $S/bench_kernel.py xcost-$v ext-$v $R/kernel_$v.json 9
  log collect $v;  $Q taskset -c 0 $PY $S/bench_collect.py xcost-$v ext-$v $R/collect_$v.json 9
  log inner $v;    $Q taskset -c 0 $PY $S/bench_inner.py xcost-$v ext-$v $R/inner_${v}_5000.json 5000 600 7
                   $Q taskset -c 0 $PY $S/bench_inner.py xcost-$v ext-$v $R/inner_${v}_1000.json 1000 600 7
done
fi
if [ $WHAT = all -o $WHAT = dv01 ]; then
rm -f $R/dv01_313.json $R/dv01_ft.json
for round in 1 2 3 4 5 6 7; do
  log dv01 3.13 round $round
  $Q $G $S/bench_dv01.py $B/dv01-313 $R/dv01_313.json --configs direct:1,collect:1 --repeats 1 --pin 0 --append
  log dv01 3.14t round $round
  $Q $FT $S/bench_dv01.py $B/dv01 $R/dv01_ft.json --configs direct:1,collect:1,collect:2,collect:4 --repeats 1 --append
  $Q $FT $S/bench_dv01.py $B/dv01 $R/dv01_ft.json --configs direct:2,direct:4 --repeats 1 --append
done
fi
log done
