#!/bin/bash
# Back-to-back check against an earlier commit's almopt: alternating fresh processes, same
# inputs, core 0; cold decide and warm Decider on funding trials (bench/ab_vs_commit.py).
#   bench/ab_vs_commit.sh 970e2d5 results/raw/ab_vs_970e2d5.jsonl
set -e
X=$(cd "$(dirname "$0")/.." && pwd); REV=$1; OUT=$(realpath -m "$2")
PY=${PY:-$HOME/alm_build/x-opt4/venv313/bin/python}
OLD=$HOME/alm_build/x-opt4/ref_$REV; rm -rf $OLD; mkdir -p $OLD
(cd $X && git archive $REV almopt) | tar -x -C $OLD          # only almopt; xo etc. from HEAD
for cfg in "5000 1000 0 9" "10000 10000 300 5"; do
  for i in 1 2 3 4; do
    for t in old new; do [ $((i % 2)) = 0 ] && t=$([ $t = old ] && echo new || echo old)
      P=$([ $t = old ] && echo $OLD || echo $X)
      cd $X && PYTHONPATH=$P:$X taskset -c 0 $PY -W ignore $X/bench/ab_vs_commit.py $cfg $t 2>/dev/null | grep '^{' >> $OUT
    done
  done
done
