# Candidate pass for one model on $TREE: build, check, cellwise, ir, sites (tables-only); released build + ir if REL=1.
source $SECH_WORK/env.sh
M=$1; O=$SECH_WORK/cand; mkdir -p $O/w $O/rel
W=$O/w/$M; rm -rf $W $W.strict
$SECH_PY $H values $M $O/$M.values.json $TREE > $O/$M.values.log 2>&1; e1=$?
$SECH_PY $H build $M higher $TREE $W > $O/$M.build.log 2>&1; e2=$?
$SECH_PY $H check $M higher $TREE $W > $O/$M.check.log 2>&1; e3=$?
( cd $O && PYTHONPATH=$TREE/modelx-cython:$TREE/modelx PYTHON_GIL=0 RPIPE_KEYS=label $SECH_PY $SECH_REPO/sech/harness/cellwise.py $M $W $O/$M.cellwise.json > $O/$M.cellwise.log 2>&1 ); e8=$?
$SECH_PY $H ir $M higher $TREE $W > $O/$M.ir.log 2>&1; e4=$?
RW=$O/rel/$M
if [ "${REL:-0}" = 1 ]; then rm -rf $RW; $SECH_PY $H build $M released $TREE $RW > $O/$M.relbuild.log 2>&1; $SECH_PY $H ir $M released $TREE $RW > $O/$M.relir.log 2>&1; RB=$RW
else for d in tc2 tc; do [ -d $SECH_WORK/$d/rel/$M ] && { RB=$SECH_WORK/$d/rel/$M; break; }; done; fi
$SECH_PY $SECH_REPO/sech/harness/blocks_sites.py --compare $W/${M}H_nomx_cy $RB/${M}_nomx_cy > $O/$M.sites.log 2>&1; e7=$?
echo "cand $M done values $e1 build $e2 check $e3 cellwise $e8 ir $e4 sites $e7 rel $RB"
