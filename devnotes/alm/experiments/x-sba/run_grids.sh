#!/bin/bash
# H5/H6 grids (export runtime): all cases on the 500-bond book; three on the 5000-bond book.
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
for c in cert_lin cert_kink lots hom hom0 hom_rebal cert_rebal cert_kink_annual hom_annual; do
  $PY run_sba.py grid --runtime export --case $c --n-bonds 500 --out results/grid_${c}_500.json || echo "FAILED $c 500"
done
for c in cert_kink hom hom_rebal; do
  $PY run_sba.py grid --runtime export --case $c --n-bonds 5000 --fine 101 --wide 101 --coarse 16 --out results/grid_${c}_5000.json || echo "FAILED $c 5000"
done
echo done
