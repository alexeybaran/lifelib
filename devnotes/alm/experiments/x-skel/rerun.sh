#!/bin/sh
# X-SKEL: reproduce every headline number of REPORT.md from the built artifacts (~9 min alone).
#   build B (main):  /home/user/alm_build/x-skel/build313h  (Market.rate in the hash store)
#   build A:         /home/user/alm_build/x-skel/build313   (dv01_sec's dense Market.rate spec)
# Rebuild with:  python build.py DIR [--rate-hash]   (~25 min each; not part of this script)
# Every timed section runs under the machine-wide lock: whole processes through quiet-run, or
# (--lock) the timed recursion only, after an unlocked setup.  Single thread, core 0.
set -e
cd "$(dirname "$0")"
PY=/home/user/.venv-alm/bin/python
Q=/home/user/alm_build/quiet-run
A=/home/user/alm_build/x-skel/build313
B=/home/user/alm_build/x-skel/build313h
O=results/rerun
mkdir -p $O
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
T="taskset -c 0"

# 1. compiled full runs, shipped book (14 points): split, identities, replay, RSS, repeats
$Q $T $PY run.py --runtime compiled --build $B --book shipped --n-open 200 --repeats 7 \
   --json $O/full_compiledB_shipped_b200.json --dump-liab $O/liab_shipped.pkl
$Q $T $PY run.py --runtime compiled --build $B --book shipped --n-open 5000 --repeats 7 \
   --json $O/full_compiledB_shipped_b5000.json
# 2. memory finding: build A (dense Market.rate) on the same run
$Q $T $PY run.py --runtime compiled --build $A --book shipped --n-open 200 --repeats 0 \
   --json $O/full_compiledA_shipped_b200.json
# 3. compiled full run, 1,050 policies, 5,000 bonds
$Q $T $PY run.py --runtime compiled --build $B --book 1050 --n-open 5000 --repeats 0 --no-replay \
   --json $O/full_compiledB_twins1050_b5000.json
# 4. H4: recursion + strategy, exported vs compiled, back to back under the lock
#    (exported: liabilities injected from step 1's dump, so setup is the market only)
for n in 200 5000; do
  $T $PY run.py --runtime exported --build $B --book shipped --n-open $n --mode bench --lock \
     --inject-liab $O/liab_shipped.pkl --repeats 7 --json $O/bench_exported_b$n.json
  $T $PY run.py --runtime compiled --build $B --book shipped --n-open $n --mode bench --lock \
     --repeats 7 --json $O/bench_compiled_b$n.json
done
# 5. liabilities: exported vs compiled on closes -1, 11, 23 (39 Valuation collects)
$Q $T $PY run.py --runtime exported --build $B --book shipped --mode liabsubset --json $O/liab_exported.json
$Q $T $PY run.py --runtime compiled --build $B --book shipped --mode liabsubset --json $O/liab_compiled.json
# 6. exported full run, shipped book, 200 bonds (~3 min)
$Q $T $PY run.py --runtime exported --build $B --book shipped --n-open 200 --repeats 0 \
   --json $O/full_exported_shipped_b200.json

$PY table.py $O
