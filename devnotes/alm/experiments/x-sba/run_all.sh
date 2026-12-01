#!/bin/bash
# Full measurement chain (≈1.5 h on a loaded machine). Only run_timing.sh takes the quiet-run lock.
cd "$(dirname "$0")"
L=/home/user/alm_build/x-sba
/home/user/.venv-alm/bin/python build.py compile --case cert_kink --n-bonds 5000 > $L/compile.log 2>&1 || echo "COMPILE FAILED"
./run_grids.sh > $L/grids.log 2>&1
./run_oracle.sh > $L/oracle.log 2>&1
./run_memory.sh > $L/memory.log 2>&1
./run_timing.sh 1 7 > $L/timing.log 2>&1
/home/user/.venv-alm/bin/python analyze.py > results/analysis_tables.md
echo ALLDONE
