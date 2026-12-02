#!/bin/bash
# Timings (no monitor), pinned to core 0, run under /home/user/alm_build/quiet-run by the caller:
#   /home/user/alm_build/quiet-run ./run_timing.sh
cd "$(dirname "$0")"
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}
O=results/timing
mkdir -p $O
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)" | tee $O/load.txt
for r in 1 2 3; do
  for rt in live export compiled; do
    for spec in "cert_kink 0" "hom 2"; do
      set -- $spec
      for L in L2 L1 L2rel; do
        [ $rt = compiled ] && [ $L = L1 ] && continue
        lay=$L; extra=""
        [ $L = L2rel ] && { lay=L2; extra=--emulate-release; }
        taskset -c 0 $PY run_xl.py solve --layout $lay --runtime $rt --case $1 --method $2 $extra \
          --out $O/${rt}_${L}_$1_m$2_r$r.json > /dev/null || echo "FAILED $rt $L $1 $2 $r"
      done
    done
  done
done
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a $O/load.txt
