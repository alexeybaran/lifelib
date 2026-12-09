#!/bin/sh
# usage: builds_liab14.sh NAME   W14 liability builds (lite + horizon 600 + stresses), under the
# timing lock, into /root/alm_build/m2/w14/NAME; log /root/alm_build/m2/w14/builds_liab.log.
S=$(cd "$(dirname "$0")" && pwd)
B=/root/alm_build/m2/w14
WT=$(cd "$S/../../../../.." && pwd)
MX=/home/user/alm_build/m2-n1-mxcy:/home/user/alm_build/m2-modelx:$WT
PY=${PY:-/root/.venv-alm/bin/python}
PYCFLAGS=$($PY -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))")
ARGS="--shocks 12,24,36 --model lite --spec small --sample $S/samples/sample_liab14.py"
for name in "$@"; do
  cflags=""; realcc=gcc
  case $name in
    liab_clangO0*) cflags=-O0; realcc=clang ;;
    liab_O3*)      ;;
    *) echo "unknown build $name"; continue ;;
  esac
  echo "== $name $(date -u +%FT%TZ) PYTHONPATH=$MX extra-O=$cflags cc=$realcc args=$ARGS py=$PY" >> $B/builds_liab.log
  unset CFLAGS
  if [ -n "$cflags" ]; then export CFLAGS="$PYCFLAGS $cflags"; fi
  env PYTHONPATH=$MX S0A_REALCC=$realcc /home/user/alm_build/quiet-run \
    $PY $S/build_liab14.py $B/$name $ARGS -- --log-level INFO >> $B/builds_liab.log 2>&1
  echo "== $name exit $?" >> $B/builds_liab.log
done
