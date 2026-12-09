#!/bin/sh
# F8: the 8-trial Bermuda sequence (f3/trials.py time shared: rule policy, shared value table),
# pro-rata funding (its own solved sequence) and Milestone I funding (F3's sequence), processes
# in turn; N pairs (default 3).
cd "$(dirname "$0")/../f3"
PY=/root/.venv-alm/bin/python
for i in $(seq ${1:-3}); do
  M2_CHECKS=0 M2_FUNDING=prorata M2_OUT=../f8/results/berm_prorata taskset -c 3 $PY trials.py time shared || exit 1
  M2_CHECKS=0 M2_FUNDING=m1 M2_OUT=../f8/results/berm_m1 taskset -c 3 $PY trials.py time shared || exit 1
done
