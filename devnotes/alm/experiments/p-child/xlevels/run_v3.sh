#!/bin/bash
# Three levels (Val[v] > Path[k] > Trial[b]): peak RSS and retention, Brent (hom, method 2).
cd "$(dirname "$0")"
PY=${PY:-/home/user/alm_build/p-child/venv/bin/python}
mkdir -p results/v3
for rt in live export; do
  for dates in 0 0,1; do
    $PY run_xl.py solve --layout V3 --runtime $rt --case hom --method 2 --dates $dates --monitor --inspect \
      --out results/v3/${rt}_V3_hom_m2_d${dates/,/}.json || echo FAILED $rt $dates
  done
done
echo done
