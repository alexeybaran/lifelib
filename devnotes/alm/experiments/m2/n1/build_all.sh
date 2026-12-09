#!/bin/sh
# Build K, C100, C5000 with the stock modelx-cython (m2-mxcy) into /root/alm_build/m2/n1 and
# with the c2 change (m2-n1-mxcy) into /root/alm_build/m2/n1/c2.
B=/root/alm_build/m2/n1
P=/root/.venv-alm/bin/python
for v in base c2; do
  if [ $v = base ]; then R=$B; export N1_MXCY=/home/user/alm_build/m2-mxcy;
  else R=$B/c2; export N1_MXCY=/home/user/alm_build/m2-n1-mxcy; fi
  mkdir -p $R
  $P build.py K $R/K 100 > $R/K.out 2>&1
  $P build.py C $R/C100 100 > $R/C100.out 2>&1
  $P build.py C $R/C5000 100 5000 > $R/C5000.out 2>&1
done
echo BUILDALL done
