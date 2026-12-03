source /home/user/alm_build/rev10-scratch/env.sh
cd $CORE
O=/home/user/alm_build/rev10-scratch
for suite in lib pure model live; do
  s=$(date +%s.%N)
  case $suite in
   lib) nice -n 19 $PY -m pytest -q -p no:cacheprovider tests/test_almcore.py tests/test_mandate.py > $O/suite_$suite.out 2>&1;;
   pure) ALMCORE_PURE=1 nice -n 19 $PY -m pytest -q -p no:cacheprovider tests/test_almcore.py > $O/suite_$suite.out 2>&1;;
   model) nice -n 19 $PY -m pytest -q -p no:cacheprovider tests/test_model.py > $O/suite_$suite.out 2>&1;;
   live) nice -n 19 $PY -m pytest -q -p no:cacheprovider tests/test_live.py > $O/suite_$suite.out 2>&1;;
  esac
  e=$(date +%s.%N); echo "$suite $(tail -1 $O/suite_$suite.out) wall=$(echo "$e-$s"|bc)" >> $O/suites.log
done
echo done >> $O/suites.log
