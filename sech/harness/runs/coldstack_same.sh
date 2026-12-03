# coldstack on ea86cae: released text on eb7fcc4 (reference build) vs the tables-only text on ea86cae.
source $SECH_WORK/env.sh
export PROPOSED=$TABLES2 REFERENCE=$TABLES2
cd $SECH_REPO
for M in WP_UK_SEC WOL_UK_SEC ULB_UK_SEC PA_UK_SEC; do
  O=$SECH_WORK/cold3/$M; rm -rf $O
  PYTHONPATH="$PROPOSED/modelx-cython:$PROPOSED/modelx" PYTHON_GIL=0 $SECH_PY sech/harness/coldstack.py prepare $M $O $SECH_WORK/tc2/rel/$M $SECH_WORK/tc2/w/$M > $SECH_WORK/cold3/$M.prepare.log 2>&1; e1=$?
  PYTHONPATH="$PROPOSED/modelx-cython:$PROPOSED/modelx" PYTHON_GIL=0 $SECH_PY sech/harness/coldstack.py bracket $O > $SECH_WORK/cold3/$M.bracket.log 2>&1; e2=$?
  echo "$M cold3 done prepare $e1 bracket $e2"
done
echo "cold3 ALLDONE"
