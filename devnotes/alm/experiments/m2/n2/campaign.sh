#!/bin/sh
# N2 timing campaign: 5 processes per configuration, appended to results/solve.jsonl with
# tag TAG.  Run the whole campaign under /home/user/alm_build/quiet-run (one lock holder).
# Pinning: one core (taskset -c 3) as N1; the parallel fill on cores 0-3 (stated per tag).
# usage: /home/user/alm_build/quiet-run sh campaign.sh TAG
set -e
cd "$(dirname "$0")"
TAG=${1:-c1}
PY=/root/.venv-alm/bin/python
PYFT=/root/.venv-alm-ft/bin/python
OUT=results/solve.jsonl
for n in 100 5000; do
  for i in 1 2 3 4 5; do
    # before: N1's form K (c2), N1 set-up, f10 solver, one core
    ALM_NATIVE=/root/alm_build/m2/n2/native_n1 taskset -c 3 $PY solve.py run n1 $n --tag ${TAG}_n1_c3 --save
    # after, f10 solver (8 trials): fill in 1 thread on one core; 4 threads on cores 0-3
    N2_THREADS=1 N2_SOLVER=f10 taskset -c 3 $PY solve.py run n2 $n --tag ${TAG}_n2_f10_t1_c3 --save
    N2_THREADS=4 N2_SOLVER=f10 taskset -c 0-3 $PY solve.py run n2 $n --tag ${TAG}_n2_f10_t4_c0-3 --save
    # after, no verification trial (7 trials, same x)
    N2_THREADS=1 N2_SOLVER=nov taskset -c 3 $PY solve.py run n2 $n --tag ${TAG}_n2_nov_t1_c3 --save
    N2_THREADS=4 N2_SOLVER=nov taskset -c 0-3 $PY solve.py run n2 $n --tag ${TAG}_n2_nov_t4_c0-3 --save
    # lever isolation: no fill (rows valued lazily by the first trial), one core
    N2_THREADS=0 N2_SOLVER=f10 taskset -c 3 $PY solve.py run n2 $n --tag ${TAG}_n2_f10_t0_c3 --save
    # secant to 1e-7
    N2_THREADS=4 N2_SOLVER=sec taskset -c 0-3 $PY solve.py run n2 $n --tag ${TAG}_n2_sec_t4_c0-3 --save
    # free-threaded 3.14t, GIL disabled
    ALMCORE_PATH=/root/alm_build/core1/pkg314t ALM_NATIVE=/root/alm_build/m2/n2/native_ft \
    ALM_KERN17=/root/alm_build/m2/n2/kern17_ft N2_BUILD=/root/alm_build/m2/n2/K2ft \
    N2_THREADS=1 N2_SOLVER=nov taskset -c 3 $PYFT -X gil=0 solve.py run n2 $n --tag ${TAG}_ft_n2_nov_t1_c3 --save
    ALMCORE_PATH=/root/alm_build/core1/pkg314t ALM_NATIVE=/root/alm_build/m2/n2/native_ft \
    ALM_KERN17=/root/alm_build/m2/n2/kern17_ft N2_BUILD=/root/alm_build/m2/n2/K2ft \
    N2_THREADS=4 N2_SOLVER=nov taskset -c 0-3 $PYFT -X gil=0 solve.py run n2 $n --tag ${TAG}_ft_n2_nov_t4_c0-3 --save
  done
done
echo campaign $TAG done
