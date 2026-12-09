#!/bin/sh
# Timings: every process under quiet-run, pinned to core 3; 5 rounds, configurations interleaved
# within a round; each process: liability (collect), link (path), first run, 4 repeats (new items).
# Optimised builds (KL_O3 + liab_O3): feeds cap / sec7 / sec14 at 100 and 5,000 instruments.
# Prototyping builds (KL_clangO0 + liab_clangO0): sec7 / sec14 at 100 and 5,000.
S=$(cd "$(dirname "$0")" && pwd)
Q=/home/user/alm_build/quiet-run
P=/root/.venv-alm/bin/python
O=/root/alm_build/m2/n3
for round in 1 2 3 4 5; do
  for cfg in "cap 100" "sec7 100" "sec14 100" "cap 5000" "sec7 5000" "sec14 5000"; do
    N3_ASSET=$O/a/KL_O3 N3_LIAB=$O/b/liab_O3 $Q taskset -c 3 $P $S/run3.py time $cfg 4
  done
  for cfg in "sec7 100" "sec14 100" "sec7 5000" "sec14 5000"; do
    N3_ASSET=$O/a/KL_clangO0 N3_LIAB=$O/b/liab_clangO0 $Q taskset -c 3 $P $S/run3.py time $cfg 4
  done
done
echo TIMEALL done
