#!/bin/bash
# Timings (protocol: fresh process per repeat, taskset -c 0, >= 7 repeats; uptime load in each JSON).
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
R=${REPEATS:-7}
mkdir -p results/timing
for rep in $(seq 1 $R); do
  for rt in live export compiled; do
    for c in cert_kink hom; do
      taskset -c 0 $PY run_sba.py trialtime --runtime $rt --case $c --n-bonds 5000 --repeats 9 \
        --out results/timing/trial_${rt}_${c}_5000_r${rep}.json || echo "FAILED trial $rt $c"
    done
    taskset -c 0 $PY run_sba.py solve --runtime $rt --case cert_kink --n-bonds 5000 --method 0 --del-paths \
      --out results/timing/solve_${rt}_cert_kink_m0_5000_r${rep}.json || echo "FAILED solve $rt"
    taskset -c 0 $PY run_sba.py solve --runtime $rt --case hom --n-bonds 5000 --method 2 --del-paths \
      --out results/timing/solve_${rt}_hom_m2_5000_r${rep}.json || echo "FAILED solve hom $rt"
  done
done
echo done
