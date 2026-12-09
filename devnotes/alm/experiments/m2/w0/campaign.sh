#!/bin/sh
# W0 timing campaign: 5 processes per configuration on the optimised build (b_O3, native -O3),
# appended to results/time.jsonl and results/solve.jsonl with tags TAG_*.  Run the whole campaign
# under /home/user/alm_build/quiet-run (one lock holder); the load at start is recorded per process.
# Pinning: one core (taskset -c 3) as N1-N3; the 4-thread fill on cores 0-3 (stated in the tag).
# usage: /home/user/alm_build/quiet-run sh campaign.sh TAG
set -e
cd "$(dirname "$0")"
TAG=${1:-c1}
PY=/root/.venv-alm/bin/python
export OPENBLAS_NUM_THREADS=1 ALM_NATIVE=/root/alm_build/m2/w0/native W0_BUILD=/root/alm_build/m2/w0/b_O3
for i in 1 2 3 4 5; do
  # first run (rows valued lazily, as N1/N3 timed it) and repeat, captured liabilities
  for n in 100 1000 5000; do
    W0_THREADS=0 taskset -c 3 $PY time_w0.py $n cap --tag ${TAG}_t0_c3
  done
  # the linked liability model (7 and 14 SEC policies)
  for f in sec7 sec14; do for n in 100 5000; do
    W0_THREADS=0 taskset -c 3 $PY time_w0.py $n $f --tag ${TAG}_t0_c3
  done; done
  # the opening fill first (1 thread on one core; 4 threads on cores 0-3), then the runs
  W0_THREADS=1 taskset -c 3 $PY time_w0.py 5000 cap --tag ${TAG}_t1_c3
  W0_THREADS=4 taskset -c 0-3 $PY time_w0.py 5000 cap --tag ${TAG}_t4_c0-3
  # the Bermuda solve, the path given (N2's figure) and from a fresh process (reported as it
  # falls out, one thread only: the owner dropped the fresh-process target)
  for n in 100 5000; do
    W0_THREADS=1 taskset -c 3 $PY solve_w0.py given $n --tag ${TAG}_given_t1_c3 --save
    W0_THREADS=4 taskset -c 0-3 $PY solve_w0.py given $n --tag ${TAG}_given_t4_c0-3 --save
    W0_T0=$(date +%s.%N) W0_THREADS=1 taskset -c 3 $PY solve_w0.py fresh $n --tag ${TAG}_fresh_t1_c3 --save
  done
  # the batch: N valuation paths in one process (simple run and Bermuda solve each)
  for n in 1 4 16; do
    BATCH_MODE=seq taskset -c 3 $PY batch_w0.py $n 1 --tag ${TAG}_seq_t1_c3 --save
    BATCH_MODE=seq taskset -c 0-3 $PY batch_w0.py $n 4 --tag ${TAG}_seq_t4_c0-3 --save
    BATCH_MODE=pipe taskset -c 0-3 $PY batch_w0.py $n 4 --tag ${TAG}_pipe_t4_c0-3 --save
  done
  # every run item kept (no release): the memory a batch holds otherwise, and the same results
  BATCH_KEEP=1 BATCH_MODE=seq taskset -c 3 $PY batch_w0.py 4 1 --tag ${TAG}_keep_t1_c3 --save
done
echo campaign $TAG done
