#!/bin/bash
# After the review fixes: funding-solve rows plain / del / nested, live and export,
# Brent and bisection; modelx frozen at cf0da32 (/home/user/alm_build/p-child/frozen-v3).
cd "$(dirname "$0")"
export PYTHONPATH=/home/user/alm_build/p-child/frozen-v3
export XL_BUILD=/home/user/alm_build/p-child/xlevels-v3
PY=/home/user/alm_build/p-child/venv/bin/python
O=results/review_fix
mkdir -p $O
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)"
for rt in live export; do
  for spec in "hom 2" "cert_kink 0"; do
    set -- $spec
    $PY run_xl.py solve --layout L2 --runtime $rt --case $1 --method $2 --monitor --out $O/${rt}_L2_$1_m$2.json || echo FAIL
    $PY run_xl.py solve --layout L2 --runtime $rt --case $1 --method $2 --monitor --emulate-release --out $O/${rt}_L2rel_$1_m$2.json || echo FAIL
    $PY run_xl.py solve --layout L5 --runtime $rt --case $1 --method $2 --monitor --out $O/${rt}_L5_$1_m$2.json || echo FAIL
    XL_GC=0 $PY run_xl.py solve --layout L2 --runtime $rt --case $1 --method $2 --monitor --emulate-release --out $O/${rt}_L2rel_nogc_$1_m$2.json || echo FAIL
  done
done
$PY check_answers.py $O/*.json > $O/answers_check.txt
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)"
