#!/bin/sh
# Hazards, the declared-range test and the K+ detail costs.  Under quiet-run.
cd "$(dirname "$0")"
P=/root/.venv-alm/bin/python
export OPENBLAS_NUM_THREADS=1
$P hazards.py > results/hazards.log 2>&1
sh ranges.sh
for n in 100 5000; do for f in KP K C; do
  taskset -c 3 $P kpcost.py $f cy $n >> results/kpcost.log 2>&1
done; done
for f in KP K C; do taskset -c 3 $P kpcost.py $f live 100 >> results/kpcost.log 2>&1; done
taskset -c 3 $P kpcost.py KP live 5000 >> results/kpcost.log 2>&1
echo MISC done
