#!/bin/bash
# Peak RSS and retention, 5,000 bonds, 9 paths, one fresh process per row, monitor on.
# Usage: run_memory.sh RUNTIME [LAYOUTS...]
cd "$(dirname "$0")"
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}
rt=$1; shift
LAYOUTS=${@:-L2 L1 L3 L4}
mkdir -p results/memory
for L in $LAYOUTS; do
  for spec in "cert_kink 0" "hom 2" "cert_kink 3"; do
    set -- $spec
    $PY run_xl.py solve --layout $L --runtime $rt --case $1 --method $2 --monitor --inspect \
        --out results/memory/${rt}_${L}_$1_m$2.json || echo "FAILED $rt $L $1 $2"
  done
done
for spec in "cert_kink 0" "hom 2" "cert_kink 3"; do
  set -- $spec
  [[ " $LAYOUTS " == *" L1 "* ]] && $PY run_xl.py solve --layout L1 --runtime $rt --case $1 --method $2 --monitor \
      --emulate-release --out results/memory/${rt}_L1rel_$1_m$2.json || true
done
echo done
