# One model's final acceptance on ea86cae ($TABLES2): the tables-only text and the released text, then the sites.
source $SECH_WORK/env.sh
M=$1; R=$SECH_WORK/tc2
W=$R/w/$M; rm -rf $W; mkdir -p $R/w $R/rel
$SECH_PY $H values $M $R/$M.values.json $TABLES2 > $R/$M.values.log 2>&1; e1=$?
$SECH_PY $H build $M higher $TABLES2 $W > $R/$M.build.log 2>&1; e2=$?
$SECH_PY $H check $M higher $TABLES2 $W > $R/$M.check.log 2>&1; e3=$?
$SECH_PY $H ir $M higher $TABLES2 $W > $R/$M.ir.log 2>&1; e4=$?
RW=$R/rel/$M; rm -rf $RW
$SECH_PY $H build $M released $TABLES2 $RW > $R/$M.relbuild.log 2>&1; e5=$?
$SECH_PY $H ir $M released $TABLES2 $RW > $R/$M.relir.log 2>&1; e6=$?
$SECH_PY $SECH_REPO/sech/harness/blocks_sites.py --compare $W/${M}H_nomx_cy $RW/${M}_nomx_cy > $R/$M.sites.log 2>&1; e7=$?
echo "$M done values $e1 build $e2 check $e3 ir $e4 relbuild $e5 relir $e6 sites $e7"
