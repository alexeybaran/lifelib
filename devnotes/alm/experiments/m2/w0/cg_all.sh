#!/bin/sh
# Callgrind of the regions of cg_run.py on the optimised build (b_O3, native -O3), not timed:
# the simple policy at 100 and 5,000 instruments (captured liabilities), linked to the 14-policy
# SEC model at 100, and W1's rule tape at 100 and 5,000.
# -> /root/alm_build/m2/w0/cg/TAG.out.K (K = region) and results/cg/TAG.REGION.json
S=$(cd "$(dirname "$0")" && pwd)
O=/root/alm_build/m2/w0
CG=$O/cg
mkdir -p $CG $S/results/cg
PY=/root/.venv-alm/bin/python
export ALM_NATIVE=$O/native W0_BUILD=$O/b_O3 OPENBLAS_NUM_THREADS=1
REG="path link_path first_item first_m0 first_m1 repeat_item repeat_m0 repeat_m1"
run() {  # TAG CORE ARGS...
  tag=$1; core=$2; shift 2
  taskset -c $core valgrind --tool=callgrind --callgrind-out-file=$CG/$tag.out $PY $S/cg_run.py "$@" > $CG/$tag.log 2>&1
  i=1; for r in $REG; do $PY $S/cgparts.py $CG/$tag.out.$i > $S/results/cg/$tag.$r.json; i=$((i+1)); done
  echo done $tag
}
case "$1" in
  a) run simple_100 ${2:-2} simple 100 cap; run simple_5000 ${2:-2} simple 5000 cap ;;
  b) run sec14_100 ${2:-1} simple 100 sec14; run rule_100 ${2:-1} tape 0_rule_100; run rule_5000 ${2:-1} tape 0_rule_5000 ;;
esac
