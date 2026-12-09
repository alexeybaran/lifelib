#!/bin/sh
# usage: checks_all.sh KIND PLAIN  -- check_w1.py on every tape
cd "$(dirname "$0")"
# the references were recorded with OpenBLAS on one thread (ddot above 10,000 terms splits
# across threads, and the sum then depends on the thread count): the same here
export OPENBLAS_NUM_THREADS=1
for t in 0_replay_5000 run2_replay_5000 run2x_replay_5000 run3_replay_5000 run4_replay_5000 \
         runberm_replay_5000 runenc_replay_5000 rungm_replay_5000 0_rule_5000 0_fixed_5000 \
         0_fixed_100 0_rule_100 0_fixedm_5000 0_fixedm_100; do
  timeout 3000 /root/.venv-alm/bin/python check_w1.py $t $1 $2 2>&1 | head -1 | cut -c1-300
done
