#!/bin/bash
# Timings under the machine-wide lock (/home/user/alm_build/quiet-run), in chunks < 3 min.
# taskset -c 0, fresh process per repeat.  Usage: ./run_timing.sh [first_rep] [last_rep]
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
Q=/home/user/alm_build/quiet-run
mkdir -p results/timing
for rep in $(seq ${1:-1} ${2:-7}); do
  # chunk 1: per-trial times, 3 runtimes x 2 strategies, back to back
  $Q bash -c "for rt in live export compiled; do for c in cert_kink hom; do
      taskset -c 0 $PY run_sba.py trialtime --runtime \$rt --case \$c --n-bonds 5000 --repeats 9 \
        --out results/timing/trial_\${rt}_\${c}_5000_r${rep}.json || echo FAILED trial \$rt \$c; done; done" 2>> results/timing/quiet_run_load.txt
  # chunk 2: 9-path solves (bisection on certified; Brent on the deflated residual, homogeneous)
  $Q bash -c "for rt in live export compiled; do
      taskset -c 0 $PY run_sba.py solve --runtime \$rt --case cert_kink --n-bonds 5000 --method 0 --del-paths \
        --out results/timing/solve_\${rt}_cert_kink_m0_5000_r${rep}.json || echo FAILED solve \$rt
      taskset -c 0 $PY run_sba.py solve --runtime \$rt --case hom --n-bonds 5000 --method 2 --del-paths \
        --out results/timing/solve_\${rt}_hom_m2_5000_r${rep}.json || echo FAILED solve hom \$rt; done" 2>> results/timing/quiet_run_load.txt
done
echo done
