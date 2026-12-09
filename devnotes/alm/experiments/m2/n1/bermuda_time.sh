#!/bin/sh
# Bermuda timings: 5 processes per configuration in turn, under quiet-run on core 3.
Q=/home/user/alm_build/quiet-run
P=/root/.venv-alm/bin/python
B=/root/alm_build/m2/n1
for round in 1 2 3 4 5; do
  for cfg in "K 5000" "C 5000" "K 100" "C 100"; do
    N1_BUILD=$B N1_MXCY=/home/user/alm_build/m2-mxcy $Q taskset -c 3 $P bermuda.py time $cfg
    N1_BUILD=$B/c2 N1_MXCY=/home/user/alm_build/m2-n1-mxcy $Q taskset -c 3 $P bermuda.py time $cfg
  done
done
echo BERMUDA done
