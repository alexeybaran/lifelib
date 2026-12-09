#!/bin/sh
# Declared maximum ranges: form C built with the instrument index declared up to 541 (the 100
# book + 441 new issues) instead of 5,441; the 100 book and the 5,000 book run on it.
# Under quiet-run.
cd "$(dirname "$0")"
P=/root/.venv-alm/bin/python
$P build.py C /root/alm_build/m2/w6/C541 100 541 > /root/alm_build/m2/w6/C541.log 2>&1
for n in 100 5000; do
  W6_BUILD=/root/alm_build/m2/w6/C541 W6_CHECK_TAG=_numax541 OPENBLAS_NUM_THREADS=1 \
    $P check.py C cy $n > results/ranges_C541_$n.log 2>&1
  echo "exit $?" >> results/ranges_C541_$n.log
done
echo RANGES done
