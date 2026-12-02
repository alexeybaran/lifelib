#!/bin/bash
# The parametric path and the inner-loop policies (~6 min).  Raw JSONL to $XOPT4_RAW.
set -u
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt4/venv313/bin/python}
export XOPT4_RAW=${XOPT4_RAW:-$(cd .. && pwd)/results/raw}
one() { taskset -c 0 "$PY" -W ignore "$@" > /dev/null 2>> "$XOPT4_RAW/param.err" || echo "FAILED $*" >> "$XOPT4_RAW/param.err"; }
for s in 5000:1000:7 10000:10000:5; do IFS=: read N M R <<< "$s"
  for q in shock trials; do one bench_seq.py $q $N $M param 0 $R; done
  for pol in optimiser rule first_of_trial; do for rep in exact fast; do
    one bench_policy.py $N $M $pol $rep 10; done; done
done
echo done
