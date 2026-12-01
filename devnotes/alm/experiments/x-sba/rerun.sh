#!/bin/bash
# Reproduce the headline numbers of REPORT.md from already-built artifacts (export, compiled,
# locked export under /home/user/alm_build/x-sba).  ~6-8 minutes on a quiet machine.
# Outputs go to results/rerun/; a compact table is printed at the end.
set -u
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
FT=/home/user/.venv-alm-ft/bin/python
O=results/rerun
mkdir -p $O
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)"
# 1. per-trial time, 5000-bond book (6800 instruments), 600 months
for rt in live export compiled; do
  taskset -c 0 $PY run_sba.py trialtime --runtime $rt --case cert_kink --n-bonds 5000 --repeats 9 --out $O/trial_$rt.json
done
# 2. full 9-path solves: certified bisection, homogeneous Brent on the deflated residual
for rt in live export compiled; do
  taskset -c 0 $PY run_sba.py solve --runtime $rt --case cert_kink --n-bonds 5000 --method 0 --del-paths --out $O/solve_${rt}_cert.json
  taskset -c 0 $PY run_sba.py solve --runtime $rt --case hom --n-bonds 5000 --method 2 --del-paths --out $O/solve_${rt}_hom.json
done
# 3. memory: 40 trials per path, plain collect vs collect + del Path[k] (export runtime)
for mode in collect collect+del; do
  $PY run_sba.py memory --runtime export --case cert_kink --n-bonds 5000 --mode $mode --trials 40 --out $O/mem_$mode.json
done
# 4. independent replay of the 500-bond certified solve
$PY run_sba.py solve --runtime export --case cert_kink --n-bonds 500 --method 0 --out $O/solve_export_cert_500.json
$PY oracle.py --solve-json $O/solve_export_cert_500.json --out $O/oracle_cert_500.json > /dev/null
# 5. lot-size case: non-monotone feasibility near the bisection answer (path g_twist)
$PY run_sba.py grid --runtime export --case lots --n-bonds 500 --paths 6 --coarse 3 --fine 201 --wide 3 --out $O/grid_lots_path6.json
# 6. lockstep solve over all paths, Trial2.collect on 1 and 4 workers (3.14t, GIL off)
for w in 1 4; do $FT run_lockstep_ft.py --workers $w --out $O/lockstep_w$w.json > /dev/null; done
$PY rerun_table.py
