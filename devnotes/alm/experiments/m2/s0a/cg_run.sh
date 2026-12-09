#!/bin/sh
# usage: cg_run.sh BUILD OUT.out INPUT [PYTHONPATH]
# Callgrind of one run_cfg.py run (Actual.collect, then Valuation.collect on the base curve and the
# shock): instructions are counted only inside the compiled collects (toggle on
# _mx_collect_evaluate: Actual's collect, which computes the policies' openings and the market
# and ESG values they need, and each Valuation collect). Summaries by cgsum.py and cg_calls.py.
S=$(cd "$(dirname "$0")" && pwd)
BUILD=$1; OUT=$2; INPUT=$3
PP=${4:-/home/user/alm_build/m2-mxcy:/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-s0a}
PYTHONPATH=$PP valgrind --tool=callgrind --collect-atstart=no \
  --toggle-collect='*_mx_collect_evaluate*' --callgrind-out-file=$OUT \
  /root/.venv-alm/bin/python $S/run_cfg.py $BUILD --input $INPUT --shocks=-1,0 --quiet \
  > ${OUT%.out}.log 2>&1
/root/.venv-alm/bin/python /root/alm_build/m2/native-analysis/cgsum.py $OUT 12 > ${OUT%.out}.sum
/root/.venv-alm/bin/python $S/cg_calls.py $OUT '^rlock_acquire$' '^rlock_release$' \
  '_mx_collect_evaluate' >> ${OUT%.out}.sum
