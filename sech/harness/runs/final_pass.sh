# Final pass on compiler HASH (r5/tables-only): the tree by git archive, then every model's tables-only text (values,
# build, check, cellwise, ir, sites) and released text (build, ir), three models at a time, into $O.
HASH=$1; T=$SECH_TREES/c${HASH:0:7}-mf83a55a-l04d69db; G=${MODELX_CYTHON_GIT:?a clone of modelx-cython}
if [ ! -d $T/modelx-cython ]; then
  mkdir -p $T/modelx-cython; cp -r $SECH_TREES/cea86caebe9c7-mf83a55a-l04d69db/modelx $T/
  for i in 1 2 3; do git -C $G fetch -q origin r5/tables-only && break; sleep 5; done
  git -C $G archive $HASH | tar -x -C $T/modelx-cython || { echo "final tree failed"; exit 1; }
fi
git -C $G rev-parse $HASH > $SECH_WORK/cand/final_hash.txt
sed -e "s#O=$SECH_WORK/cand;#O=$SECH_WORK/final_${HASH:0:7};#" $SECH_WORK/cand/accept.sh > $SECH_WORK/cand/accept_final.sh
printf '%s\n' MYGA_US_SEC VA_US_SEC IP_UK_SEC FIA_US_SEC RILA_US_SEC DIA_US_SEC IUL_US_SEC VUL_US_SEC WholeLife_US_SEC UL_US_SEC ULSG_US_SEC SPIA_US_SEC PA_UK_SEC WP_UK_SEC WOL_UK_SEC Term_UK_SEC CI_UK_SEC ULB_UK_SEC Term_US_SEC \
  | TREE=$T REL=1 xargs -P 3 -I{} bash $SECH_WORK/cand/accept_final.sh {}
echo "final ALLDONE"
