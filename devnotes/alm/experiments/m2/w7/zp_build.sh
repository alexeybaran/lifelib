#!/bin/sh
# Candidate 2 (zero pages at item creation): W6's forms C and K+ rebuilt with the W7 compiler,
# with (zp) and without (nozp: -DMX_NO_ZERO_PAGES, the memset as before) the change.
# Output /root/alm_build/m2/w7/zp/{C,KP}_{zp,nozp}.  Run under quiet-run.
cd "$(dirname "$0")/../w6"
export W6_MXCY=/home/user/alm_build/m2-w7-mxcy
for f in ${@:-C KP}; do
  for v in zp nozp; do
    if [ $v = nozp ]; then export CPPFLAGS=-DMX_NO_ZERO_PAGES; else unset CPPFLAGS; fi
    /root/.venv-alm/bin/python build.py $f /root/alm_build/m2/w7/zp/${f}_$v 100 5441
  done
done
