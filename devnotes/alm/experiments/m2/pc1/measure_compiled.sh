#!/bin/sh
# PC1 compiled measurements (packages built by mx2cy in WORKDIR); one process per run under quiet-run.
set -e
P=$(dirname "$(readlink -f "$0")")
W=$1; OUT=$2
export HOME=/root PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy
PY=${PY:-/root/.venv-alm/bin/python}
cd "$W"
for T in 120 600; do
  for pkg in Full_nomx_cy W12_nomx_cy W1_nomx_cy; do
    for rep in 1 2 3; do
      /home/user/alm_build/quiet-run $PY "$P/run_pc1.py" run . $pkg $T --ref ref_full600.json 2>/dev/null | tail -1 >> "$OUT"
    done
  done
done
