#!/bin/bash
# Timings for P-CHILD; run as  /home/user/alm_build/quiet-run ./run_timing.sh
# modelx: base = 9cbd034 (/home/user/alm_build/p-child/base), head = 189d731 (frozen-final).
cd "$(dirname "$0")"
PY=/home/user/alm_build/p-child/venv/bin/python
O=results/timing
mkdir -p $O
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)" | tee $O/load.txt
: > $O/hotpath.jsonl; : > $O/overhead.jsonl
for r in 1 2 3; do
  for b in base frozen-final; do
    PYTHONPATH=/home/user/alm_build/p-child/$b taskset -c 1 $PY r08_bench.py >> $O/hotpath.jsonl
    PYTHONPATH=/home/user/alm_build/p-child/$b taskset -c 1 $PY r08b_bench_collect.py >> $O/hotpath.jsonl
  done
  for rt in live export; do
    PYTHONPATH=/home/user/alm_build/p-child/frozen-final taskset -c 1 $PY bench_overhead.py $rt >> $O/overhead.jsonl
  done
done
echo "load mid: $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a $O/load.txt
./xprem/run_workers.sh
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a $O/load.txt
