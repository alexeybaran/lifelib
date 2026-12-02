#!/bin/bash
# Export + compile the portfolio model for (N, M), run it on the three runtimes, compare.
# usage: run_runtimes.sh N M DIR
cd "$(dirname "$0")"
PY=${PY:-$HOME/alm_build/x-opt2/venv/bin/python}
N=$1; M=$2; DIR=${3:-$HOME/alm_build/x-opt2/compiled_${1}_${2}}
mkdir -p $DIR
if [ ! -d $DIR/xopt2_model_cy ]; then (cd $DIR && $PY $OLDPWD/../portfolio/compile.py . $N $M | tail -1); fi
for RT in live export compiled; do
  taskset -c 0 $PY runcheck.py $RT $N $M $DIR/$RT.pkl $DIR 2>&1 | grep '^{' | cut -c1-160
done
$PY parity.py $DIR $N $M
