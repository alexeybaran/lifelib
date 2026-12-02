#!/bin/bash
# Reproduce X-LEVELS (about 40 min; builds go to /home/user/alm_build/x-levels).
set -u
cd "$(dirname "$0")"
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}; FT=/home/user/.venv-alm-ft/bin/python
$PY xlbuild.py compile --layouts L2                       # 3.13 compiled L2
$FT xlbuild.py compile --layouts L2 --locked Data         # 3.14t compiled L2 (workers)
./run_memory.sh live; ./run_memory.sh export; ./run_memory.sh compiled L2
./run_release.sh live export compiled
./run_v3.sh; ./run_v3rel.sh
for rt in live export compiled; do $PY probe_release.py --runtime $rt --out results/probe_release_$rt.json; done
for rt in live export; do $PY probe_nest4.py --runtime $rt --out results/probe_nest4_$rt.json; done
$PY probe_inspect.py; $PY probe_l2p.py; $PY probe_l2p.py "_space._parent._parent."
$PY repro_gaps.py --json results/repro_gaps.json
$FT ft_parallel.py build; XLEV_ACC="_space._parent._parent." $FT ft_parallel.py build
/home/user/alm_build/quiet-run ./run_timing.sh
/home/user/alm_build/quiet-run ./run_workers.sh
/home/user/alm_build/quiet-run ./run_ft_parallel.sh
$PY table.py results/memory/*.json results/v3/*.json > results/memory_table.txt
$PY check_answers.py > results/answers_check.txt
$PY timing_table.py
