#!/bin/bash
cd "$(dirname "$0")"
L=/home/user/alm_build/x-sba
/home/user/.venv-alm/bin/python build.py compile --case cert_kink --n-bonds 5000 > $L/compile.log 2>&1 || echo "COMPILE FAILED"
./run_grids.sh > $L/grids.log 2>&1
./run_oracle.sh > $L/oracle.log 2>&1
./run_memory.sh > $L/memory.log 2>&1
./run_timing.sh > $L/timing.log 2>&1
for w in 1 4; do for r in 1 2 3; do /home/user/.venv-alm-ft/bin/python run_lockstep_ft.py --workers $w --out results/timing/lockstep_ft_w${w}_r${r}.json > /dev/null || echo "FAILED ft $w"; done; done
echo ALLDONE
