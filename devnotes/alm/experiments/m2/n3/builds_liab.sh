#!/bin/sh
# usage: builds_liab.sh NAME ...  N3 liability builds (the lite model with the asset horizon in its
# collect), each under the timing lock, into /root/alm_build/m2/n3/b/NAME; log b/builds.log.
# Compiler: modelx-cython alm/m2-n3 (/home/user/alm_build/m2-n3-mxcy), modelx m2-modelx.
S=$(cd "$(dirname "$0")" && pwd)
B=/root/alm_build/m2/n3/b
mkdir -p $B
WT=/home/user/alm_build/m2-n3
MX=/home/user/alm_build/m2-n3-mxcy:/home/user/alm_build/m2-modelx:$WT
PY=/root/.venv-alm/bin/python
PYCFLAGS=$($PY -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))")
ARGS="--shocks 60 --model lite --spec small --sample $S/samples/sample_liab.py"
for name in "$@"; do
  cflags=""; realcc=gcc
  case $name in
    liab_clangO0) cflags=-O0; realcc=clang ;;     # prototyping (S0a's recommended build)
    liab_O3)      ;;                              # optimised: Python's CFLAGS (-O3), gcc
    *) echo "unknown build $name"; continue ;;
  esac
  echo "== $name $(date -u +%FT%TZ) PYTHONPATH=$MX extra-O=$cflags cc=$realcc args=$ARGS" >> $B/builds.log
  unset CFLAGS
  if [ -n "$cflags" ]; then export CFLAGS="$PYCFLAGS $cflags"; fi
  env PYTHONPATH=$MX S0A_REALCC=$realcc /home/user/alm_build/quiet-run \
    $PY $S/build_liab.py $B/$name $ARGS -- --log-level INFO >> $B/builds.log 2>&1
  echo "== $name exit $?" >> $B/builds.log
done
