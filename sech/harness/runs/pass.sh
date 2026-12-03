# One pass on a modelx-cython commit of the fast-reads branch: a compiler tree at HASH, then for each model the
# tables-only text (build, check, ir) and the released text (build, ir), two models at a time, then the table.
#   pass.sh HASH [MODEL ...]      REL=0 skips the released builds (then (b) uses the released text on ea86cae)
source $SECH_WORK/env.sh
HASH=$1; shift
MODELS=${@:-"Term_US_SEC ULB_UK_SEC CI_UK_SEC WholeLife_US_SEC Term_UK_SEC SPIA_US_SEC WOL_UK_SEC UL_US_SEC IP_UK_SEC PA_UK_SEC ULSG_US_SEC WP_UK_SEC VUL_US_SEC DIA_US_SEC IUL_US_SEC FIA_US_SEC VA_US_SEC RILA_US_SEC MYGA_US_SEC"}
T=$SECH_TREES/c${HASH:0:7}-mf83a55a-l04d69db
if [ ! -d $T ]; then
  cp -r $SECH_TREES/cea86caebe9c7-mf83a55a-l04d69db $T
  ( cd $T/modelx-cython && for i in 1 2 3 4; do git fetch -q origin r5/tables-only-fast-reads && break; sleep $((i*5)); done; git checkout -q $HASH ) || { echo "fr tree failed"; exit 1; }
fi
O=$SECH_WORK/fr/${HASH:0:7}; mkdir -p $O
echo "$(cd $T/modelx-cython && git log --oneline -1)" > $O/compiler.txt
one() {
  M=$1; W=$O/w/$M; RW=$O/rel/$M; rm -rf $W $W.strict $RW; mkdir -p $O/w $O/rel
  $SECH_PY $H build $M higher $T $W > $O/$M.build.log 2>&1; e2=$?
  $SECH_PY $H check $M higher $T $W > $O/$M.check.log 2>&1; e3=$?
  $SECH_PY $H ir $M higher $T $W > $O/$M.ir.log 2>&1; e4=$?
  e5=-; e6=-
  if [ "${REL:-1}" = 1 ]; then
    $SECH_PY $H build $M released $T $RW > $O/$M.relbuild.log 2>&1; e5=$?
    $SECH_PY $H ir $M released $T $RW > $O/$M.relir.log 2>&1; e6=$?
    $SECH_PY $SECH_REPO/sech/harness/blocks_sites.py --compare $W/${M}H_nomx_cy $RW/${M}_nomx_cy > $O/$M.sites.log 2>&1; e7=$?
  else
    for d in tc2 tc; do [ -d $SECH_WORK/$d/rel/$M ] && { RB=$SECH_WORK/$d/rel/$M; break; }; done
    $SECH_PY $SECH_REPO/sech/harness/blocks_sites.py --compare $W/${M}H_nomx_cy $RB/${M}_nomx_cy > $O/$M.sites.log 2>&1; e7=$?
  fi
  echo "fr ${HASH:0:7} $M done build $e2 check $e3 ir $e4 relbuild $e5 relir $e6 sites $e7"
}
export -f one; export O T HASH REL
printf "%s\n" $MODELS | xargs -P 2 -I{} bash -c 'source $SECH_WORK/env.sh; one {}'
$SECH_PY $SECH_WORK/fr/table.py $O > $O/table.md 2>&1
echo "fr ${HASH:0:7} ALLDONE"
