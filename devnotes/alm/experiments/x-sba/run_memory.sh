#!/bin/bash
# H7: peak RSS and retained objects vs number of trials, by nest expression. One fresh process each.
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
mkdir -p results/memory
for rt in live export; do
  $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode collect --trials 1 --paths 0 --out results/memory/${rt}_5000_baseline_1path_1trial.json
  for n in 5 40; do
    for mode in collect collect+del lockstep handle handle+clear direct+del; do
      $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode $mode --trials $n --out results/memory/${rt}_5000_${mode}_${n}.json || echo "FAILED $rt $mode $n"
    done
  done
  $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode direct --trials 5 --out results/memory/${rt}_5000_direct_5.json
  $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode direct --trials 40 --paths 0 --out results/memory/${rt}_5000_direct_40_1path.json
  for n in 5 40; do
    $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 500 --mode direct --trials $n --out results/memory/${rt}_500_direct_${n}.json
    $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 500 --mode collect --trials $n --out results/memory/${rt}_500_collect_${n}.json
  done
done
echo done
