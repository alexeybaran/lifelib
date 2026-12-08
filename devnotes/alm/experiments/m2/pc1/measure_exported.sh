#!/bin/sh
# PC1 exported/live measurements; each run in its own process under quiet-run.
# Usage: measure_exported.sh WORKDIR OUT.jsonl   (WORKDIR holds the exported packages and ref_full600.json)
set -e
P=$(dirname "$(readlink -f "$0")")
W=$1; OUT=$2
export HOME=/root PYTHONPATH=/home/user/alm_build/m2-modelx
PY=${PY:-/root/.venv-alm/bin/python}
cd "$W"
for T in 120 600; do
  for pkg in Full_nomx W12_nomx W1_nomx W120_nomx; do
    for rep in 1 2 3; do
      /home/user/alm_build/quiet-run $PY "$P/run_pc1.py" run . $pkg $T --ref ref_full600.json | tail -1 >> "$OUT"
    done
  done
done
