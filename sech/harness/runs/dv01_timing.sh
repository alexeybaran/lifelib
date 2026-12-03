# DV01 timing as dv01-sec.md: 1,050 policies, Direct and Collect, 1 and 4 workers (one fresh process per build and
# route gives both), five rounds, the order of the six runs rotated each round.
source $SECH_WORK/env.sh
cd $SECH_WORK/dv01/timing
SECR=$DV01_SEC_SRC/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sec.py
SECHR=$SECH_REPO/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sech.py
run() { # tag route round
  case $1 in
    sec_cb) pp="$COLLECT/modelx-cython:$COLLECT/modelx:$DV01_SEC_SRC"; r=$SECR; b=../build_sec_cb;;
    sec_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$DV01_SEC_SRC"; r=$SECR; b=../build_sec_ea;;
    sech_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$SECH_REPO"; r=$SECHR; b=../build_sech;;
  esac
  c=""; [ $2 = collect ] && c=--collect
  PYTHONPATH=$pp PYTHON_GIL=0 $SECH_PY $r --compiled --build $b --workers 4 --policies 1050 $c --json $1.$2.$3.json > $1.$2.$3.log 2>&1
  echo "$1 $2 round $3 exit $?"
}
RUNS=(sec_cb:direct sec_ea:direct sech_ea:direct sec_cb:collect sec_ea:collect sech_ea:collect)
for k in 1 2 3 4 5; do
  n=${#RUNS[@]}
  for i in $(seq 0 $((n-1))); do
    j=$(( (i + (k-1)) % n )); [ $((k % 2)) = 0 ] && j=$(( n - 1 - j ))
    p=${RUNS[$j]}; run ${p%%:*} ${p#*:} $k
  done
done
echo "timing ALLDONE"
