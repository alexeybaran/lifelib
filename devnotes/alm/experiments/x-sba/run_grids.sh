#!/bin/bash
# H5/H6 grids: every case on the 500-bond book, the two main cases on the 5000-bond book (export runtime).
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
for c in cert_lin cert_kink lots hom hom0; do
  $PY run_sba.py grid --runtime export --case $c --n-bonds 500 --out results/grid_${c}_500.json || echo "FAILED $c 500"
done
for c in cert_kink hom lots; do
  $PY run_sba.py grid --runtime export --case $c --n-bonds 5000 --out results/grid_${c}_5000.json || echo "FAILED $c 5000"
done
echo done
