#!/bin/bash
# X-COST measurement sequence (after the dv01 builds exist). Single-thread runs pinned to CPU 0.
set -e
X=/home/user/lifelib/devnotes/alm/experiments/x-cost; S=$X/src; R=$X/results; B=/home/user/alm_build/x-cost
FT=/home/user/.venv-alm-ft/bin/python; G=/home/user/.venv-alm/bin/python
export PYTHONPATH=$S
cd $B
step() { echo "== $(date +%T) $* | $(uptime)"; }
if [ "${SKIP_DV01:-0}" != 1 ]; then
step dv01 3.13
$G $S/bench_dv01.py $B/dv01-313 $R/dv01_313.json --configs direct:1,collect:1 --repeats 7 --pin 0
fi
for v in ft 313; do
  PY=$FT; [ $v = 313 ] && PY=$G
  step boundary $v;  taskset -c 0 $PY $S/bench_boundary.py xcost-$v ext-$v $R/boundary_$v.json 1000000 9
  step kernel $v;    taskset -c 0 $PY $S/bench_kernel.py xcost-$v ext-$v $R/kernel_$v.json 9
  step collect $v;   taskset -c 0 $PY $S/bench_collect.py xcost-$v ext-$v $R/collect_$v.json 9
  step inner $v;     taskset -c 0 $PY $S/bench_inner.py xcost-$v ext-$v $R/inner_${v}_5000.json 5000 600 7
  taskset -c 0 $PY $S/bench_inner.py xcost-$v ext-$v $R/inner_${v}_1000.json 1000 600 7
done
step done
