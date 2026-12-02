#!/bin/bash
# P-CHILD on X-PREM's per-point premium calibration: Calib (child Trial[p] items, kept per point),
# CalibR (the same with `del Trial[p]` after each residual) and CalibN (child Trial declares
# collect; Trial.collect(p) per residual).  modelx frozen at the HEAD of alm/p-child.
cd "$(dirname "$0")"
export PYTHONPATH=/home/user/alm_build/p-child/frozen-head:.
PY=/home/user/alm_build/p-child/venv/bin/python
FT=/home/user/alm_build/p-child/venv-ft/bin/python
B=/home/user/alm_build/p-child/xprem/b313x
mkdir -p results
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)" > results/load.txt
: > results/live.jsonl; : > results/export.jsonl
for sh in calib calibr calibn; do
  timeout 3000 $PY bench.py live $B $sh --n 5 --repeats 1 --results >> results/live.jsonl
  timeout 3000 $PY bench.py export $B $sh --n 100 --repeats 3 --results >> results/export.jsonl
done
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)" >> results/load.txt
