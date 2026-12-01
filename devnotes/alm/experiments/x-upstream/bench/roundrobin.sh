#!/bin/bash
# Interleaved head-to-head of the four compiled builds (same inputs, fresh process each, core 0).
cd /home/user/lifelib/devnotes/alm/experiments/x-upstream/bench
X=/home/user/alm_build/x-upstream; I=$X/inputs; R=$X/venv-rel/bin/python; A=/home/user/.venv-alm/bin/python
for round in 1 2 3 4 5; do
  for cfg in "rel $R $X/build-rel" "bp $R $X/build-bp" "bpboth $R $X/build-bp-both" "base $A $X/build-base"; do
    set -- $cfg
    ./runbench.sh rr_${1}_b10000_l1_round$round $2 $3 compiled $I/b10000_s2_t13 1 1
  done
done
for round in 1 2 3; do
  for cfg in "rel $R $X/build-rel" "bp $R $X/build-bp" "bpboth $R $X/build-bp-both" "base $A $X/build-base"; do
    set -- $cfg
    ./runbench.sh rr_${1}_b1000_l2_round$round $2 $3 compiled $I/b1000_s2_t13 2 1 --solver-errors nan
  done
done
./runbench.sh full_base_b10000_t121_l1 $A $X/build-base compiled $I/b10000_s2_t121 1 1
./runbench.sh full_bpboth_b10000_t121_l1 $R $X/build-bp-both compiled $I/b10000_s2_t121 1 1
echo RRDONE
