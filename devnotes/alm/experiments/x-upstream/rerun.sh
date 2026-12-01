#!/bin/bash
# X-UPSTREAM: reproduce the headline numbers from already-built artifacts (no builds).
# Usage: rerun.sh [kernel|run|all]   (default all; about 8-10 min on a quiet machine)
#   kernel : BondPortfolio Valuation.npv(b) (4 compiled builds) vs the batch kernel, same process,
#            10,000 bonds x 13 dates x 1 scenario (130,000 bond-points), bit-exactness checked on all.
#   run    : run.py (ROUNDS=n, default 2) (upstream driver) output level 1 on 10,000 x 13 x 1 and level 2 on 1,000 x 13 x 1,
#            4 compiled builds + export, interleaved, pinned to core 0.
# Artifacts: /home/user/alm_build/x-upstream/{build-rel,build-bp,build-bp-both,build-base,kernel_build,inputs}
# Each section is short enough to be wrapped in /home/user/alm_build/quiet-run.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
X=/home/user/alm_build/x-upstream
I=$X/inputs
R=$X/venv-rel/bin/python          # CPython 3.13, PyPI modelx 0.33.0 (+ modelx-cython 0.1.0 for the rel build)
A=/home/user/.venv-alm/bin/python # CPython 3.13, owner's modelx / modelx-cython (baseline)
OUT=$HERE/results/rerun_$(date +%Y%m%d_%H%M%S)
mkdir -p $OUT
SEC=${1:-all}
BUILDS="rel:$R:$X/build-rel bp:$R:$X/build-bp bpboth:$R:$X/build-bp-both base:$A:$X/build-base"
echo "loadavg at start: $(cut -d' ' -f1-3 /proc/loadavg)" | tee $OUT/load.txt

if [ "$SEC" = kernel ] || [ "$SEC" = all ]; then
  for b in $BUILDS; do
    IFS=: read lab py build <<< "$b"
    taskset -c 0 $py -B $HERE/kernel/compare.py --build $build --mode compiled --inputs $I/b10000_s2_t13 \
      --kernel $X/kernel_build --repeats 3 --items 13 --label $lab --out $OUT/kernel_$lab.json > /dev/null 2> $OUT/kernel_$lab.err \
      || echo "kernel compare $lab FAILED (see $OUT/kernel_$lab.err)"
  done
fi

if [ "$SEC" = run ] || [ "$SEC" = all ]; then
  for round in $(seq 1 ${ROUNDS:-2}); do
    for b in $BUILDS; do
      IFS=: read lab py build <<< "$b"
      for cfg in "l1 b10000_s2_t13 1" "l2 b1000_s2_t13 2 --solver-errors nan"; do
        set -- $cfg; tag=$1; inp=$2; lvl=$3; shift 3
        o=$X/out/rerun_${lab}_$tag; rm -rf $o
        BONDPORTFOLIO_BUILD=$build taskset -c 0 $py -B $X/lifelib-assets/bond_portfolio/run.py --inputs $I/$inp \
          --out $o --mode compiled --scen 1 --output-level $lvl "$@" > /dev/null 2>&1 \
          && cp $o/run_summary.json $OUT/run_${lab}_${tag}_r$round.json || echo "run.py $lab $tag FAILED"
      done
    done
  done
  o=$X/out/rerun_export_l1; rm -rf $o
  BONDPORTFOLIO_BUILD=$X/build-rel taskset -c 0 $R -B $X/lifelib-assets/bond_portfolio/run.py --inputs $I/b1000_s2_t13 \
    --out $o --mode export --scen 1 --output-level 1 > /dev/null 2>&1 && cp $o/run_summary.json $OUT/run_export_l1b1000_r1.json
fi
echo "loadavg at end: $(cut -d' ' -f1-3 /proc/loadavg)" | tee -a $OUT/load.txt
python3 $HERE/bench/table.py $OUT
