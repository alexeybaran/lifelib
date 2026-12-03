#!/bin/bash
source /home/user/alm_build/rev5-scratch/env.sh
cd /home/user/alm_build/review-core1-adv/devnotes/alm/core
O=/home/user/alm_build/rev5-scratch
echo "== library compiled"; date
$PY -m pytest -q -p no:cacheprovider tests/test_almcore.py tests/test_mandate.py > $O/pytest_lib.out 2>&1; tail -1 $O/pytest_lib.out
echo "== library pure"; date
ALMCORE_PURE=1 $PY -m pytest -q -p no:cacheprovider tests/test_almcore.py tests/test_mandate.py > $O/pytest_lib_pure.out 2>&1; tail -1 $O/pytest_lib_pure.out
echo "== model"; date
/usr/bin/env time -v true 2>/dev/null
$PY -m pytest -q -p no:cacheprovider --durations=15 tests/test_model.py > $O/pytest_model.out 2>&1; tail -1 $O/pytest_model.out
echo "== live"; date
$PY -m pytest -q -p no:cacheprovider tests/test_live.py > $O/pytest_live.out 2>&1; tail -1 $O/pytest_live.out
date
