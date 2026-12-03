# cellwise.py on the latest ea86cae acceptance build of each model (tc3, else tc2, else tc), one JSON per model.
source $SECH_WORK/env.sh
mkdir -p $SECH_WORK/cellwise
for M in ${@:-Term_US_SEC ULB_UK_SEC CI_UK_SEC WholeLife_US_SEC Term_UK_SEC SPIA_US_SEC WOL_UK_SEC UL_US_SEC IP_UK_SEC PA_UK_SEC ULSG_US_SEC WP_UK_SEC VUL_US_SEC DIA_US_SEC IUL_US_SEC FIA_US_SEC VA_US_SEC RILA_US_SEC MYGA_US_SEC}; do
  for d in tc3 tc2 tc; do [ -d $SECH_WORK/$d/w/$M/${M}H_nomx_cy ] && { W=$SECH_WORK/$d/w/$M; break; }; done
  ( cd $SECH_WORK/cellwise && PYTHONPATH=$TABLES2/modelx-cython:$TABLES2/modelx PYTHON_GIL=0 RPIPE_KEYS=label \
      $SECH_PY $SECH_REPO/sech/harness/cellwise.py $M $W $M.json > $M.log 2>&1 ); echo "cellwise $M $? $W"
done
