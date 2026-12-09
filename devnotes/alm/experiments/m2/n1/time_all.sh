#!/bin/sh
# Timings: every process under quiet-run, pinned to core 3, 5 processes per configuration in
# turn (configurations interleaved round by round), each a first run and 4 repeats (new items).
# Then the live and exported models once each.  Appends to results/time.jsonl.
Q=/home/user/alm_build/quiet-run
P=/root/.venv-alm/bin/python
B=/root/alm_build/m2/n1
for round in 1 2 3 4 5; do
  for cfg in "K cy 100" "C cy 100" "K cy 5000" "C cy 5000"; do
    N1_BUILD=$B N1_MXCY=/home/user/alm_build/m2-mxcy $Q taskset -c 3 $P run_model.py time $cfg 4
    N1_BUILD=$B/c2 N1_MXCY=/home/user/alm_build/m2-n1-mxcy $Q taskset -c 3 $P run_model.py time $cfg 4
  done
done
for cfg in "K ex 100" "K ex 5000" "C ex 100" "C ex 5000" "K live 100" "K live 5000" "C live 100"; do
  N1_BUILD=$B $Q taskset -c 3 $P run_model.py time $cfg 1
done
echo TIMEALL done
