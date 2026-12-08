#!/bin/sh
# PC2 run times: one process per run under quiet-run, 3 repeats per mode.
set -e
P=$(dirname "$(readlink -f "$0")")
W=$1; OUT=$2
export HOME=/root PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy
PY=${PY:-/root/.venv-alm/bin/python}
cd "$W"
for rep in 1 2 3; do
  for mode in whole blockonly loop live exported stepcost; do
    rm -rf Host_nomx
    /home/user/alm_build/quiet-run $PY "$P/run_pc2.py" . $mode 2>/dev/null | tail -1 >> "$OUT"
  done
done
