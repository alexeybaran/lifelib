# callgrind of the Direct route, 1 worker, 70 policies, both builds on ea86cae.
source $SECH_WORK/env.sh
cd $SECH_WORK/dv01/prof
SECR=$DV01_SEC_SRC/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sec.py
SECHR=$SECH_REPO/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sech.py
for tag in sec_ea sech_ea; do
  case $tag in
    sec_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$DV01_SEC_SRC"; r=$SECR; b=$SECH_WORK/dv01/build_sec_ea;;
    sech_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$SECH_REPO"; r=$SECHR; b=$SECH_WORK/dv01/build_sech;;
  esac
  rm -rf book_$tag; mkdir book_$tag
  PYTHONPATH=$pp PYTHON_GIL=0 $SECH_PY -c "
import runpy; m=runpy.run_path('$r', run_name='notmain'); m['write_book']('book_$tag', 70)"
  PYTHONPATH=$pp PYTHON_GIL=0 valgrind --tool=callgrind --callgrind-out-file=$tag.cg $SECH_PY $r --run $b --workers 1 --input book_$tag > $tag.out 2> $tag.err
  echo "prof $tag exit $?"
done
echo "prof ALLDONE"
