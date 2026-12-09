#!/bin/sh
# One attempt at live form C on the 5,000 book (address space capped at 12 GB, 60 min).
cd "$(dirname "$0")"
ulimit -v 12000000
a=$(date +%s.%N)
OPENBLAS_NUM_THREADS=1 timeout 3600 taskset -c 3 /root/.venv-alm/bin/python wrun.py C live 5000 --tag live_c5000 > results/live_c5000.log 2>&1
echo "exit $? wall $(echo "$(date +%s.%N) - $a" | bc)" >> results/live_c5000.log
