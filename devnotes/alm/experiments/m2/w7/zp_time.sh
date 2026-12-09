#!/bin/sh
# Candidate 2 timings: zpcost.py, 5 fresh processes per configuration in turn, core 3.
# Run under /home/user/alm_build/quiet-run.  -> results/zpcost.jsonl
cd "$(dirname "$0")"
echo "loadavg at start: $(cat /proc/loadavg)"
export OPENBLAS_NUM_THREADS=1
for r in 1 2 3 4 5; do
  for n in 100 5000; do
    for b in C_zp C_nozp KP_zp KP_nozp; do
      f=${b%_*}
      python3 waitq.py; taskset -c 3 /root/.venv-alm/bin/python zpcost.py $f /root/alm_build/m2/w7/zp/$b $n | cut -c1-160
    done
  done
done
echo "loadavg at end: $(cat /proc/loadavg)"
