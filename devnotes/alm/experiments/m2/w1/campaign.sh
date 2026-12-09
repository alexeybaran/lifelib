#!/bin/sh
# W1 timing campaign: 5 processes per configuration, pinned to one core (taskset -c 3) as N1.
# Run the whole campaign under /home/user/alm_build/quiet-run (one lock holder).
# usage: /home/user/alm_build/quiet-run sh campaign.sh TAG
cd "$(dirname "$0")"
TAG=${1:-c1}
PY=/root/.venv-alm/bin/python
for i in 1 2 3 4 5; do
  for t in 0_replay_5000 0_fixed_5000 run2_replay_5000 run2x_replay_5000 run3_replay_5000 \
           run4_replay_5000 runberm_replay_5000 runenc_replay_5000 rungm_replay_5000 \
           0_rule_100 0_fixed_100 0_fixedm_5000 0_fixedm_100; do
    taskset -c 3 $PY time_w1.py $t --tag $TAG
  done
  taskset -c 3 $PY time_w1.py 0_replay_5000 --tag ${TAG}_plain --plain
  taskset -c 3 $PY time_w1.py 0_fixed_5000 --tag ${TAG}_plain --plain
  for r in 0 runberm; do
    taskset -c 3 $PY time_step.py $r --tag $TAG
  done
done
echo campaign $TAG done
