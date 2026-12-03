# Per-entry reports at 1,050 policies, 1 and 4 workers, Direct and Collect, for the three builds, from the runners'
# child mode (one fresh process each); the book is the runner's own write_book.
source $SECH_WORK/env.sh
cd $SECH_WORK/dv01/vals
SECR=$DV01_SEC_SRC/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sec.py
SECHR=$SECH_REPO/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sech.py
for tag in sec_cb sec_ea sech_ea; do
  case $tag in
    sec_cb) pp="$COLLECT/modelx-cython:$COLLECT/modelx:$DV01_SEC_SRC"; r=$SECR; b=../build_sec_cb;;
    sec_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$DV01_SEC_SRC"; r=$SECR; b=../build_sec_ea;;
    sech_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$SECH_REPO"; r=$SECHR; b=../build_sech;;
  esac
  rm -rf book_$tag; mkdir book_$tag
  PYTHONPATH=$pp PYTHON_GIL=0 $SECH_PY -c "
import runpy,sys; m=runpy.run_path('$r', run_name='notmain'); m['write_book']('book_$tag', 1050)" || echo "book $tag failed"
  for route in direct collect; do for w in 1 4; do
    c=""; [ $route = collect ] && c=--collect
    PYTHONPATH=$pp PYTHON_GIL=0 $SECH_PY $r --run $b --workers $w --input book_$tag $c > $tag.$route.$w.out 2> $tag.$route.$w.err
    echo "$tag $route $w exit $?"
  done; done
done
echo "vals ALLDONE"
