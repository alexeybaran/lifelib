# DIA released-shape text without premium_last() on a9fb25e: values, build, check, ir; and the released DIA on a9fb25e.
source $SECH_WORK/env.sh
PK=$SECH_TREES/ca9fb25e-mf83a55a-l04d69db; R=$SECH_WORK/pk
export SECH_BRANCH=$SECH_WORK/diaold/branch
M=DIA_US_SEC; W=$R/dia_hi; rm -rf $W $W.strict
$SECH_PY $H values $M $R/dia.values.json $PK > $R/dia.values.log 2>&1; e1=$?
$SECH_PY $H build $M higher $PK $W > $R/dia.build.log 2>&1; e2=$?
$SECH_PY $H check $M higher $PK $W > $R/dia.check.log 2>&1; e3=$?
$SECH_PY $H ir $M higher $PK $W > $R/dia.ir.log 2>&1; e4=$?
RW=$R/dia_rel; rm -rf $RW
$SECH_PY $H build $M released $PK $RW > $R/dia.relbuild.log 2>&1; e5=$?
$SECH_PY $H ir $M released $PK $RW > $R/dia.relir.log 2>&1; e6=$?
echo "pk DIA done values $e1 build $e2 check $e3 ir $e4 relbuild $e5 relir $e6"
