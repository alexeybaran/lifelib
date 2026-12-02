#!/bin/bash
# EMULATION rows: L2 with each finished trial released from the path formula (xlmon.release_child).
cd "$(dirname "$0")"
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}
mkdir -p results/memory
for rt in ${@:-live export}; do
  for spec in "cert_kink 0" "hom 2" "cert_kink 3"; do
    set -- $spec
    $PY run_xl.py solve --layout L2 --runtime $rt --case $1 --method $2 --monitor --emulate-release \
        --out results/memory/${rt}_L2rel_$1_m$2.json || echo "FAILED $rt $1 $2"
  done
done
echo done
