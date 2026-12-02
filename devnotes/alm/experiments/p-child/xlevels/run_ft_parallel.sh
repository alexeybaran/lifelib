#!/bin/bash
# (4b) variant L2p: compiled, 3.14t, Path.collect on 1/2/4 workers.  Run under quiet-run.
cd "$(dirname "$0")"
FT=/home/user/.venv-alm-ft/bin/python
O=results/ft_parallel${XLEV_ACC:+_pp}
mkdir -p $O
echo "load at start: $(cut -d' ' -f1-3 /proc/loadavg)" | tee $O/load.txt
for r in 1 2; do
  for w in 1 2 4; do
    for spec in "hom 2" "cert_kink 0"; do
      set -- $spec
      for rel in "" "--release"; do
        $FT ft_parallel.py run --workers $w --case $1 --method $2 $rel \
          --out $O/L2p${rel:+rel}_w${w}_$1_m$2_r$r.json > /dev/null 2>$O/L2p${rel:+rel}_w${w}_$1_m$2_r$r.err || echo FAILED $w $1 $rel
      done
    done
  done
done
echo "load at end: $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a $O/load.txt
