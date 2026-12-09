#!/bin/sh
# callgrind of the compiled model at two sizes (100 and 5000 instruments, rule run 0)
cd "$(dirname "$0")"
for t in 0_rule_100 0_rule_5000; do
  OPENBLAS_NUM_THREADS=1 valgrind --tool=callgrind --callgrind-out-file=/root/alm_build/m2/w1/cg/cg_$t.%p \
    /root/.venv-alm/bin/python cg_run.py $t > /root/alm_build/m2/w1/logs/cg_$t.log 2>&1
done
echo cg done
