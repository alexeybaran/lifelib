# Translate each accepted ea86cae build (tables-only and released text) again on a9fb25e (power-kinds branch) and
# compare the generated sources file by file. The four translate-only models take their d4f15ac builds, which are
# byte-identical to ea86cae's.
source $SECH_WORK/env.sh
PK=${TREE:?set TREE to the compiler tree}
for M in "$@"; do
  B=$SECH_WORK/tc2; for d in tc3 tc2 tc; do [ -d $SECH_WORK/$d/w/$M ] && { B=$SECH_WORK/$d; break; }; done; RB=$SECH_WORK/tc2; [ -d $RB/rel/$M ] || RB=$SECH_WORK/tc
  for kind in hi rel; do
    if [ $kind = hi ]; then W=$B/w/$M; N=${M}H; else W=$RB/rel/$M; N=$M; fi
    T=${OUTDIR:-$SECH_WORK/pk}/$M.$kind; rm -rf $T; mkdir -p $T
    cp -r $W/${N}_nomx $W/stage $W/setup.py $T/; cp $W/*.csv $T/
    ( cd $T && PYTHONPATH=$PK/modelx-cython:$PK/modelx PYTHON_GIL=0 PYTHONHASHSEED=0 \
        $SECH_PY -P -m modelx_cython $T/${N}_nomx --sample $T/stage/sample_run.py --spec $T/stage/spec_run.py \
        --setup $T/setup.py --translate-only > $T/translate.log 2>&1 ); rc=$?
    d=0; files=""
    for f in $(cd $W/${N}_nomx_cy && ls *.py *.pyx *.pxd 2>/dev/null); do
      a=$(sed '1{/^# cython: infer_types/d}' $W/${N}_nomx_cy/$f | sha256sum); b=$(sed '1{/^# cython: infer_types/d}' $T/${N}_nomx_cy/$f 2>/dev/null | sha256sum)
      [ "$a" = "$b" ] || { d=$((d+1)); files="$files $f"; }
    done
    na=$(cd $W/${N}_nomx_cy && ls *.py *.pyx *.pxd 2>/dev/null | wc -l); nb=$(cd $T/${N}_nomx_cy && ls *.py *.pyx *.pxd 2>/dev/null | wc -l)
    echo "$M $kind translate $rc files $na/$nb differing $d$files"
  done
done
echo "pk ALLDONE"
