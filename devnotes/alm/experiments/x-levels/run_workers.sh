#!/bin/bash
# (4b) Path.collect on worker threads, compiled L2 (Path has a child Space), 3.14t, Data locked.
#   /home/user/alm_build/quiet-run ./run_workers.sh
cd "$(dirname "$0")"
FT=/home/user/.venv-alm-ft/bin/python
O=results/workers
mkdir -p $O
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)" | tee $O/load.txt
for r in 1 2; do
  for w in 1 2 4; do
    for spec in "hom 2" "cert_kink 0"; do
      set -- $spec
      for rel in "" "--emulate-release"; do
        tag=${rel:+rel}
        $FT run_xl.py solve --layout L2 --runtime compiled --locked Data --workers $w --case $1 --method $2 $rel \
          --out $O/ft_L2${tag}_w${w}_$1_m$2_r$r.json > /dev/null 2> $O/ft_L2${tag}_w${w}_$1_m$2_r$r.err || echo "FAILED w$w $1 $rel r$r"
      done
    done
  done
done
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a $O/load.txt
