#!/bin/sh
# Candidate 1c: what a user without a C compiler gets, timed.  W6's form K (contract (b)) at 100
# and 5,000 instruments, live / exported / compiled, in two environments, 5 fresh processes per
# configuration, configurations in turn, core 3:
#   nocc  clean venv (venv-nocc): kernels, modelx and the model (compiled and exported) installed
#         from wheels; PATH holds the venv's bin only (no C compiler)
#   dev   W6's environment (/root/.venv-alm, kernel build directory, source trees, W6's builds)
# Run the whole script under /home/user/alm_build/quiet-run.  -> results/time_nocc.jsonl
cd "$(dirname "$0")"
W=/root/alm_build/m2/w7
export OPENBLAS_NUM_THREADS=1
echo "loadavg at start: $(cat /proc/loadavg)"
for r in 1 2 3 4 5; do
  for n in 100 5000; do
    for k in live ex cy; do
      python3 waitq.py; W7_TIMEFILE=time_nocc.jsonl W6_BUILD=$W/empty_native taskset -c 3 sh nocc.sh $W/venv-nocc crun.py K $k $n --tag c1 | cut -c1-200
      python3 waitq.py; W7_TIMEFILE=time_nocc.jsonl W7_MODE=dev W6_BUILD=/root/alm_build/m2/w6/K taskset -c 3 /root/.venv-alm/bin/python crun.py K $k $n --tag c1 | cut -c1-200
    done
  done
done
echo "loadavg at end: $(cat /proc/loadavg)"
