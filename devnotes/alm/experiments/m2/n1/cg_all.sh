#!/bin/sh
# callgrind of the first run and a repeat (cg_run.py) for FORM N; outputs in $OUT (default
# /root/alm_build/m2/n1/cg) as TAG_FORMN.out.1 (first) and .2 (repeat), summaries .json.
# usage: cg_all.sh FORM N TAG       (N1_BUILD selects the compiled builds)
OUT=${OUT:-/root/alm_build/m2/n1/cg}
mkdir -p $OUT
OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=$OUT/$3_$1$2.out \
  /root/.venv-alm/bin/python cg_run.py $1 $2 > /dev/null 2>&1
/root/.venv-alm/bin/python cgparts.py $OUT/$3_$1$2.out.1 > $OUT/$3_$1$2_first.json
/root/.venv-alm/bin/python cgparts.py $OUT/$3_$1$2.out.2 > $OUT/$3_$1$2_repeat.json
echo done $1 $2 $3
