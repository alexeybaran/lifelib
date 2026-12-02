#!/bin/sh
# X-LIAB: reproduce the headline numbers of REPORT.md from built artifacts (~10 min, quiet machine;
# compare with REPORT.md's host-B numbers, see results/HOSTS.md).
#
# Built artifacts (/home/user/alm_build/x-liab, not in the repository):
#   b313k2   CPython 3.13 build, library cache spec (t = 1,322)   python build.py DIR            (~10 min)
#   b313k2t  CPython 3.13 build, caches sized to the books (t = 760)  python build.py DIR --t 760
#   b314k2   free-threaded 3.14t build, library spec               (3.14t python) build.py DIR
#   b314k2d  the same with a dense Market.rate                     (3.14t python) build.py DIR --dense-rate
#   books/   python book.py twins 1050 DIR; python book.py hetero 2000 DIR --build b313k2;
#            python book.py hetero 10000 DIR --seed 20261202 --build b313k2;
#            compressed10000_k1000: compress_check.py --k 1000 (cf_abs+strata) on the 10,000 book
#   analysis/ per-policy arrays (analysis_run.py; --full below regenerates them, ~25 min)
# The campaign of record is campaign.sh + campaign2.sh (7 fresh processes per configuration, ~2 h)
# and the 3-repeat runs listed in REPORT.md (pooled, dense Market.rate, compressed book).
set -e
cd "$(dirname "$0")"
P13=/home/user/.venv-alm/bin/python
PFT=/home/user/.venv-alm-ft/bin/python
X=/home/user/alm_build/x-liab
A=$X/analysis
O=results/rerun
mkdir -p $O
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
T="taskset -c 0"
if [ "$1" = "--full" ]; then
  $PFT analysis_run.py --build $X/b314k2 --book $X/books/hetero2000 --s 1 --workers 4 --out $A/hetero2000_s1_all.npz
  for s in 1 2 3; do
    $PFT analysis_run.py --build $X/b314k2 --book $X/books/hetero10000 --s $s --groups 0,6 --workers 4 --out $A/hetero10000_s${s}_g06.npz
  done
  $P13 cf0.py --build $X/b313k2 --book $X/books/hetero2000 --out $A/hetero2000_cf0.npy
  $P13 cf0.py --build $X/b313k2 --book $X/books/hetero10000 --out $A/hetero10000_cf0.npy
fi
# 1. exactness: in-item shocks (restart on and off) bit for bit against per-shock items (~30 s)
$P13 exact_check.py --build $X/b313k2 --book $X/books/hetero2000 --closes=-1,11,59,119,239,359 --step 20 --json $O/exact_hetero2000.json
# 2. timings, one fresh process each (~9 min); single thread pinned to core 0
for c in "--shocks S12" "--shocks S5" "--shocks BASE"; do
  $T $P13 run_timing.py --build $X/b313k2 --book $X/books/twins1050 --mode pershock $c --json $O/twins_$(echo $c | tr -d ' -').json
done
$T $P13 run_timing.py --build $X/b313k2 --book $X/books/twins1050 --mode k --group 0 --restart 1 --json $O/twins_k_g0_r1.json
$T $P13 run_timing.py --build $X/b313k2 --book $X/books/hetero2000 --mode pershock --shocks S12 --json $O/hetero_lib_S12.json
$T $P13 run_timing.py --build $X/b313k2t --book $X/books/hetero2000 --mode pershock --shocks S5 --json $O/hetero_tight_S5.json
$T $P13 run_timing.py --build $X/b313k2t --book $X/books/compressed10000_k1000 --mode pershock --shocks S5 --json $O/compressed_tight_S5.json
#    free-threaded 3.14t: hash-store Market.rate (b314k2) does not scale; dense (b314k2d) does
for w in 1 4; do
  $PFT run_timing.py --build $X/b314k2 --book $X/books/hetero2000 --mode pershock --shocks S5 --closes 6 --workers $w --json $O/hetero_hashrate_6closes_w$w.json
  $PFT run_timing.py --build $X/b314k2d --book $X/books/hetero2000 --mode pershock --shocks S5 --workers $w --json $O/hetero_denserate_S5_w$w.json
done
$PFT run_timing.py --build $X/b314k2d --book $X/books/compressed10000_k1000 --mode pershock --shocks S5 --workers 4 --json $O/compressed_denserate_S5_w4.json
# 3. accuracy from the per-policy arrays (~2 min)
$P13 analyze.py --main $A/hetero2000_s1_all.npz --book $X/books/hetero2000 --cf0 $A/hetero2000_cf0.npy \
  --moves results/curve_moves.json --json $O/accuracy_hetero2000.json > /dev/null
(ulimit -v 7000000; $P13 analyze.py --main $A/hetero10000_s1_g06.npz --other $A/hetero10000_s2_g06.npz $A/hetero10000_s3_g06.npz \
  --book $X/books/hetero10000 --cf0 $A/hetero10000_cf0.npy --compress-only --ks 200,500,1000 \
  --features cf_abs+strata --json $O/compression_hetero10000.json > /dev/null)
$P13 rerun_table.py $O
