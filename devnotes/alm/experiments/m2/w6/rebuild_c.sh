#!/bin/sh
# After the gnet change (NONE for no netting set): rebuild forms C and CT, check C (cy, ex at
# 100 and 5,000; live at 100) and CT (cy 100), callgrind of C.  Under quiet-run.
cd "$(dirname "$0")"
P=/root/.venv-alm/bin/python
export OPENBLAS_NUM_THREADS=1
sh build_all.sh C CT
for n in 100 5000; do for k in cy ex; do $P check.py C $k $n; done; done
$P check.py C live 100
$P check.py CT cy 100
$P check.py CT cy 5000
FORMS=C sh cg_all.sh
for n in 100 5000; do taskset -c 3 $P kpcost.py C cy $n >> results/kpcost.log 2>&1; done
taskset -c 3 $P kpcost.py C live 100 >> results/kpcost.log 2>&1
echo REBUILD_C done
