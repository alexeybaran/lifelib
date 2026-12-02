#!/bin/bash
# EMULATION rows for three levels: Trial items AND Path items released after use (xlmon).
cd "$(dirname "$0")"
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}
mkdir -p results/v3
for rt in live export; do
  for spec in "hom 2" "cert_kink 0"; do
    set -- $spec
    $PY run_xl.py solve --layout V3 --runtime $rt --case $1 --method $2 --dates 0,1 --monitor \
      --emulate-release --out results/v3/${rt}_V3rel_$1_m$2_d01.json || echo FAILED $rt $1
  done
done
echo done
