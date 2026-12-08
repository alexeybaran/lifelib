#!/bin/sh
# PC1 first-pass time and peak without digests (run_pc1 without --ref), exported and compiled, T=120/600.
set -e
P=$(dirname "$(readlink -f "$0")")
W=$1; OUT=$2
export HOME=/root PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy
PY=${PY:-/root/.venv-alm/bin/python}
cd "$W"
for T in 120 600; do
  for pkg in Full_nomx W12_nomx W1_nomx Full_nomx_cy W12_nomx_cy W1_nomx_cy; do
    for rep in 1 2 3; do
      /home/user/alm_build/quiet-run $PY "$P/run_pc1.py" run . $pkg $T 2>/dev/null | tail -1 >> "$OUT"
    done
  done
done
