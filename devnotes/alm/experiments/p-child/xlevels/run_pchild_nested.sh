#!/bin/bash
# P-CHILD: nested collect (L5: Path over k, its child Trial collected per trial; V5: three
# levels, collect at each), live/export/compiled, plus compiled L2 with the real release.
# modelx at the HEAD of alm/p-child, frozen in /home/user/alm_build/p-child/frozen-head.
cd "$(dirname "$0")"
export PYTHONPATH=/home/user/alm_build/p-child/frozen-head
PY=/home/user/alm_build/p-child/venv/bin/python
CY=/home/user/.venv-alm/bin/python      # has modelx-cython (unmodified); modelx from PYTHONPATH
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)"
mkdir -p results/nested results/nogc
for rt in live export; do
  for spec in "cert_kink 0" "hom 2" "cert_kink 3"; do
    set -- $spec
    $PY run_xl.py solve --layout L5 --runtime $rt --case $1 --method $2 --monitor \
      --out results/nested/${rt}_L5_$1_m$2.json || echo "FAILED $rt L5 $1 $2"
    XL_GC=0 $PY run_xl.py solve --layout L5 --runtime $rt --case $1 --method $2 --monitor \
      --out results/nogc/${rt}_L5_$1_m$2.json || echo "FAILED nogc $rt L5 $1 $2"
  done
  for spec in "hom 2" "cert_kink 0"; do
    set -- $spec
    $PY run_xl.py solve --layout V5 --runtime $rt --case $1 --method $2 --dates 0,1 --monitor \
      --out results/nested/${rt}_V5_$1_m$2_d01.json || echo "FAILED $rt V5 $1"
  done
done
export XL_BUILD=/home/user/alm_build/p-child/xlevels-cy
for spec in "cert_kink 0" "hom 2" "cert_kink 3"; do
  set -- $spec
  $CY run_xl.py solve --layout L5 --runtime compiled --case $1 --method $2 --monitor \
    --out results/nested/compiled_L5_$1_m$2.json || echo "FAILED compiled L5 $1 $2"
  $CY run_xl.py solve --layout L2 --runtime compiled --case $1 --method $2 --monitor --emulate-release \
    --out results/memory/compiled_L2rel_$1_m$2.json || echo "FAILED compiled L2rel $1 $2"
done
$PY table.py results/memory/*.json results/v3/*.json results/nogc/*.json results/nested/*.json > results/memory_table.txt
$PY check_answers.py > results/answers_check.txt
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)"
