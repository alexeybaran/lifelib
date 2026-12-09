#!/bin/sh
# 5 rounds, fresh process each: direct (pooled_report) and collect, 1 worker, core 3.
R=/home/user/lifelib/lifelib/libraries/uslib/products/fixed_deferred_annuity/run_dv01_sec.py
B=$1; OUT=$2; shift 2
for i in $(seq 1 ${ROUNDS:-5}); do
  for route in direct collect; do
    extra=""; [ $route = collect ] && extra="--collect"
    s=$(taskset -c 3 /root/.venv-alm/bin/python $R --run $B --workers 1 $extra "$@" | tail -1 | python3 -c "import json,sys; r=json.loads(sys.stdin.read()); print(r['seconds'], r['dv01_total'], r['cs01_total'], r['policies'])")
    echo "$route $i $s" >> $OUT
  done
done
