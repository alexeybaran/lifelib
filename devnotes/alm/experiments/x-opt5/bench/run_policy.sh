#!/bin/bash
# Inner-loop policies in both reproducibility settings (~8 min).  Raw JSONL to $XOPT4_RAW.
# Fast = update in place (warm); at 10,000 / 10,000 also with column pricing (k0 = 300).
set -u
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt4/venv313/bin/python}
export XOPT4_RAW=${XOPT4_RAW:-$(cd .. && pwd)/results/raw}
one() { taskset -c 0 "$PY" -W ignore "$@" > /dev/null 2>> "$XOPT4_RAW/policy.err" || echo "FAILED $*" >> "$XOPT4_RAW/policy.err"; }
for s in 5000:1000 10000:10000; do IFS=: read N M <<< "$s"
  for pol in optimiser rule first_of_trial; do
    one bench_policy.py $N $M $pol exact 10
    one bench_policy.py $N $M $pol fast 10
    [ $N = 10000 ] && [ $pol != rule ] && one bench_policy.py $N $M $pol fast 10 300
  done
done
echo done
