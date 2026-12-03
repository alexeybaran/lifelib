# Acceptance of a changed tables-only text on ea86cae: values, build, check, ir, sites (vs the released build in RELW),
# then the domain grid.   accept2.sh MODEL RELW [--far]
source $SECH_WORK/env.sh
M=$1; RELW=$2; R=$SECH_WORK/tc3; mkdir -p $R/w
W=$R/w/$M; rm -rf $W $W.strict
$SECH_PY $H values $M $R/$M.values.json $TABLES2 > $R/$M.values.log 2>&1; e1=$?
$SECH_PY $H build $M higher $TABLES2 $W > $R/$M.build.log 2>&1; e2=$?
$SECH_PY $H check $M higher $TABLES2 $W > $R/$M.check.log 2>&1; e3=$?
$SECH_PY $H ir $M higher $TABLES2 $W > $R/$M.ir.log 2>&1; e4=$?
$SECH_PY $SECH_REPO/sech/harness/blocks_sites.py --compare $W/${M}H_nomx_cy $RELW/${M}_nomx_cy > $R/$M.sites.log 2>&1; e7=$?
echo "acc $M done values $e1 build $e2 check $e3 ir $e4 sites $e7"
cd $SECH_REPO/sech/harness
$SECH_PY domaingrid.py $M -j 1 > $R/$M.grid.log 2>&1; echo "acc $M grid $?"
if [ "$3" = "--far" ]; then $SECH_PY domaingrid.py $M -j 1 --far > $R/$M.gridfar.log 2>&1; echo "acc $M gridfar $?"; fi
