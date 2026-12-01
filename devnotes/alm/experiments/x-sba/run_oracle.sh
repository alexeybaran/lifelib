#!/bin/bash
# Solve all 9 paths (bisection, export runtime) per case, then replay with the independent oracle.
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
mkdir -p results/solves
for nb in 500 5000; do
  for c in cert_kink lots hom hom0 hom_rebal cert_rebal cert_kink_annual hom_annual; do
    [ $nb = 5000 ] && [ $c != cert_kink ] && [ $c != hom_rebal ] && continue
    [ -f results/oracle_${c}_${nb}.json ] && continue
    $PY run_sba.py solve --runtime export --case $c --n-bonds $nb --method 0 --del-paths --out results/solves/solve_export_${c}_${nb}.json || echo "FAILED solve $c $nb"
    $PY oracle.py --solve-json results/solves/solve_export_${c}_${nb}.json --out results/oracle_${c}_${nb}.json > /dev/null || echo "FAILED oracle $c $nb"
  done
done
echo done
