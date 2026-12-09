#!/bin/sh
# usage: builds_liab15.sh NAME...   W14's liability builds (w14/build_liab14.py, its sample) made
# with the W15 compiler (the ordered multi-worker collect sums), into /root/alm_build/m2/w15/NAME;
# log /root/alm_build/m2/w15/builds_liab.log.  NAME liab_O3 (PY default) or liab_O3_ft
# (PY=/root/.venv-alm-ft/bin/python ALMCORE_PATH=/root/alm_build/core1/pkg314t).
S=$(cd "$(dirname "$0")" && pwd)
W14=$S/../w14
B=/root/alm_build/m2/w15
WT=$(cd "$S/../../../../.." && pwd)
MX=/home/user/alm_build/m2-w15-mxcy:/home/user/alm_build/m2-modelx:$WT
PY=${PY:-/root/.venv-alm/bin/python}
ARGS="--shocks 12,24,36 --model lite --spec small --sample $W14/samples/sample_liab14.py"
mkdir -p $B
for name in "$@"; do
  echo "== $name $(date -u +%FT%TZ) PYTHONPATH=$MX args=$ARGS py=$PY" >> $B/builds_liab.log
  unset CFLAGS
  env PYTHONPATH=$MX S0A_REALCC=gcc $PY $W14/build_liab14.py $B/$name $ARGS -- --log-level INFO >> $B/builds_liab.log 2>&1
  echo "== $name exit $?" >> $B/builds_liab.log
done
