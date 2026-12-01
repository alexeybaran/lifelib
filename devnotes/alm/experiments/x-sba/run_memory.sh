#!/bin/bash
# H7: peak RSS and retained objects vs number of trials, by nest expression. One fresh process each.
# Memory on the shared machine is tight: the durable-ItemSpace ('direct') mode runs on 2 paths only.
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
mkdir -p results/memory
for rt in live export; do
  $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode collect --trials 1 --paths 0 --out results/memory/${rt}_5000_baseline_1path_1trial.json
  for n in 5 40; do
    for mode in collect collect+del lockstep handle handle+clear direct+del; do
      $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode $mode --trials $n --out results/memory/${rt}_5000_${mode}_${n}.json || echo "FAILED $rt $mode $n"
    done
    $PY run_sba.py memory --runtime $rt --case cert_kink --n-bonds 5000 --mode direct --trials $n --paths 0,1 --out results/memory/${rt}_5000_direct_${n}_2paths.json || echo "FAILED $rt direct $n"
  done
done
echo done
