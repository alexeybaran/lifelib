#!/bin/sh
# Callgrind of forms K, C, K+ compiled at 100 and 5,000 -> /root/alm_build/m2/w6/cg/FORM_N.*
# Under quiet-run.  Then: python pycalls.py
cd "$(dirname "$0")"
mkdir -p /root/alm_build/m2/w6/cg
for f in ${FORMS:-K C KP}; do for n in 100 5000; do
  OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=/root/alm_build/m2/w6/cg/${f}_${n}.out \
    /root/.venv-alm/bin/python cg_run.py $f $n > /root/alm_build/m2/w6/cg/${f}_${n}.log 2>&1
done; done
echo CG done
