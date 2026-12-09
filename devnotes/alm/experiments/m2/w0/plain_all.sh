#!/bin/sh
# Contract (b): the simple policy in plain order live, exported and compiled (bit-equal to each
# other) and against Milestone I's order; W1's tapes in plain order (live) against the references.
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
PY=/root/.venv-alm/bin/python
for n in 100 5000; do
  W0_PLAIN=0 $PY check_w0.py simple live $n | tail -1 | cut -c1-200
  for k in live nomx cy; do W0_PLAIN=1 $PY check_w0.py simple $k $n | tail -1 | cut -c1-200; done
  $PY plain_cmp.py $n | cut -c1-300
done
if [ "$1" = tapes ]; then
  W0_PLAIN=1 ./checks_all.sh live tape
fi
