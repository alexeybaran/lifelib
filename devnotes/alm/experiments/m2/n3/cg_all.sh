#!/bin/sh
# Callgrind of the regions of cg3_run.py for KL (optimised builds) with each feed at 100 and 5,000
# instruments, and N1's form K (captured References) for comparison; core 2, not timed.
# -> /root/alm_build/m2/n3/cg/TAG.out.N and TAG.N.json (cg3parts.py)
S=$(cd "$(dirname "$0")" && pwd)
O=/root/alm_build/m2/n3
CG=$O/cg
mkdir -p $CG
PY=/root/.venv-alm/bin/python
export N3_ASSET=$O/a/KL_O3 N3_LIAB=$O/b/liab_O3 OPENBLAS_NUM_THREADS=1
run() {  # NATIVE TAG FORM FEED N NREGIONS
  export ALM_NATIVE=$1; tag=$2; shift 2
  taskset -c 2 valgrind --tool=callgrind --callgrind-out-file=$CG/$tag.out $PY $S/cg3_run.py $1 $2 $3 > $CG/$tag.log 2>&1
  i=1; while [ $i -le $4 ]; do $PY $S/cg3parts.py $CG/$tag.out.$i > $CG/$tag.$i.json; i=$((i+1)); done
  echo done $tag
}
run $O/native KL_sec14_100 KL sec14 100 4
run $O/native KL_cap_100 KL cap 100 4
run $O/native KL_sec14_5000 KL sec14 5000 4
run $O/native KL_sec7_100 KL sec7 100 4
run /root/alm_build/m2/n1/native K_cap_100 K cap 100 2
run /root/alm_build/m2/n1/native K_cap_5000 K cap 5000 2
