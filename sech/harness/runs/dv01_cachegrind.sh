source $SECH_WORK/env.sh
cd $SECH_WORK/dv01/prof
SECR=$DV01_SEC_SRC/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sec.py
SECHR=$SECH_REPO/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sech.py
for tag in sec_ea sech_ea; do
  case $tag in
    sec_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$DV01_SEC_SRC"; r=$SECR; b=$SECH_WORK/dv01/build_sec_ea;;
    sech_ea) pp="$TABLES2/modelx-cython:$TABLES2/modelx:$SECH_REPO"; r=$SECHR; b=$SECH_WORK/dv01/build_sech;;
  esac
  rm -rf book210_$tag; mkdir book210_$tag
  PYTHONPATH=$pp PYTHON_GIL=0 $SECH_PY -c "
import runpy; m=runpy.run_path('$r', run_name='notmain'); m['write_book']('book210_$tag', 210)"
  PYTHONPATH=$pp PYTHON_GIL=0 valgrind --tool=cachegrind --cache-sim=yes --cachegrind-out-file=$tag.cache $SECH_PY $r --run $b --workers 1 --input book210_$tag > $tag.cache.out 2> $tag.cache.err
  echo "prof cache $tag exit $?"
done
echo "prof cache ALLDONE"
