#!/bin/bash
# Reproduce the X-COST headline numbers from the already-built artifacts in /home/user/alm_build/x-cost
# (about 6-8 minutes on a quiet 4-core machine). Writes results/rerun/ and prints a compact table.
# Run it ALONE; it does not take /home/user/alm_build/quiet-run itself (wrap the whole script if wanted).
set -e
X=/home/user/lifelib/devnotes/alm/experiments/x-cost; S=$X/src; O=$X/results/rerun; B=/home/user/alm_build/x-cost
FT=/home/user/.venv-alm-ft/bin/python; G=/home/user/.venv-alm/bin/python
export PYTHONPATH=$S
mkdir -p $O; rm -f $O/*.json; cd $B
echo "load at start: $(cat /proc/loadavg)"
$FT $S/bench_dv01.py $B/dv01 $O/dv01_ft.json --configs collect:1,collect:2,collect:4 --repeats 3 > /dev/null
$FT $S/bench_dv01.py $B/dv01 $O/dv01_ft.json --configs direct:1,direct:4 --repeats 1 --append > /dev/null
$G $S/bench_dv01.py $B/dv01-313 $O/dv01_313.json --configs direct:1,collect:1 --repeats 1 --pin 0 > /dev/null
taskset -c 0 $FT $S/bench_boundary.py xcost-ft ext-ft $O/boundary_ft.json 1000000 5 > /dev/null
taskset -c 0 $FT $S/bench_kernel.py xcost-ft ext-ft $O/kernel_ft.json 5 > /dev/null
taskset -c 0 $FT $S/bench_collect.py xcost-ft ext-ft $O/collect_ft.json 5 > /dev/null
taskset -c 0 $FT $S/bench_inner.py xcost-ft ext-ft $O/inner_ft_5000.json 5000 600 5 > /dev/null
taskset -c 0 $FT $S/bench_inner.py xcost-ft ext-ft $O/inner_ft_1000.json 1000 600 5 > /dev/null
echo "load at end: $(cat /proc/loadavg)"
$G $X/summarize.py $O
