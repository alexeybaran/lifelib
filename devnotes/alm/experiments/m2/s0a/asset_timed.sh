#!/bin/sh
# usage: asset_timed.sh LIAB_BUILD OUTDIR   (each step under the lock)
# Step 5: the asset package built against an unchanged liability package (clang -O0, as the
# recommended prototyping build), then the edited asset model rebuilt; then 5 fresh-process runs
# of each (both packages in one process) on the 14 shipped points, the one-tenor shock file.
S=$(cd "$(dirname "$0")" && pwd)
L=$1; O=$2; mkdir -p $O
I=/root/alm_build/m2/s0a/inputs/shipped_p60
MX=/home/user/alm_build/m2-mxcy:/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-s0a
PY=/root/.venv-alm/bin/python
export CFLAGS="$($PY -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))") -O0" CC="clang -pthread"
for step in "asset" "asset_edit --edit"; do
  set -- $step
  PYTHONPATH=$MX /home/user/alm_build/quiet-run $PY $S/asset_demo.py build $L $I $O/$1 $2 >> $O/asset_builds.jsonl
done
unset CFLAGS CC
for a in asset asset_edit; do
  echo "# $a" >> $O/asset_runs.jsonl
  PYTHONPATH=$MX /home/user/alm_build/quiet-run sh -c "for i in 1 2 3 4 5; do taskset -c 3 $PY $S/asset_demo.py run $L $I $O/$a; done" >> $O/asset_runs.jsonl
done
