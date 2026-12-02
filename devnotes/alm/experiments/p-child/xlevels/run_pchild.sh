#!/bin/bash
# P-CHILD rerun of X-LEVELS memory rows with the real release (`del Trial[b]` in live modelx,
# the releasing export __delitem__). Builds go to /home/user/alm_build/p-child/xlevels.
cd "$(dirname "$0")"
export PYTHONPATH=/home/user/alm_build/p-child/frozen-release   # modelx at 65a4bfa (release commits)
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)"
./run_memory.sh live L2; ./run_memory.sh export L2
./run_release.sh live export
# Without the gc.collect() of the monitor: what reference counting alone frees
mkdir -p results/nogc
for rt in live export; do
  for spec in "cert_kink 0" "hom 2" "cert_kink 3"; do
    set -- $spec
    XL_GC=0 $PY run_xl.py solve --layout L2 --runtime $rt --case $1 --method $2 --monitor \
      --emulate-release --out results/nogc/${rt}_L2rel_$1_m$2.json || echo "FAILED nogc $rt $1 $2"
  done
done
./run_v3rel.sh
$PY repro_gaps.py --json results/repro_gaps.json
$PY table.py results/memory/*.json results/v3/*.json results/nogc/*.json > results/memory_table.txt
$PY check_answers.py > results/answers_check.txt
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)"
