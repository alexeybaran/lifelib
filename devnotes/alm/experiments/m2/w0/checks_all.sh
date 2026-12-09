#!/bin/sh
# usage: checks_all.sh KIND [GROUP]  -- every W0 check on KIND (live | nomx | cy), one process each.
# GROUP: simple | tape | link | two | all (default).  W0_PLAIN, W0_THREADS, W0_BUILD, ALM_NATIVE
# pass through.  OpenBLAS on one thread (the references were recorded so).
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
K=$1; G=${2:-all}
PY=/root/.venv-alm/bin/python
run() { timeout 5000 $PY check_w0.py "$@" 2>&1 | tail -1 | cut -c1-400; }
if [ $G = simple ] || [ $G = all ]; then
  for n in 100 5000; do echo "simple $n"; run simple $K $n; done
fi
if [ $G = tape ] || [ $G = all ]; then
  for t in 0_replay_5000 run2_replay_5000 run2x_replay_5000 run3_replay_5000 run4_replay_5000 \
           runberm_replay_5000 runenc_replay_5000 rungm_replay_5000 0_rule_5000 0_rule_100 \
           0_fixed_5000 0_fixed_100 0_fixedm_5000 0_fixedm_100; do echo "tape $t"; run tape $K $t; done
fi
if [ $G = link ] || [ $G = all ]; then
  for f in cap sec7 sec14; do for n in 100 5000; do echo "link $f $n"; run link $K $f $n; done; done
fi
if [ $G = two ] || [ $G = all ]; then
  for n in 100 5000; do
    for p in 0 1; do run alone $K $p $n; done
    echo "twopaths $n"; run twopaths $K $n
    echo "sharebook $n"; run sharebook $K $n
  done
fi
