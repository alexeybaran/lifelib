#!/bin/sh
# usage: runs.sh OUTFILE NAME:BUILD[:pp] ...   (pp = 9599 for the 9599e52 builds, else 52ed2a8)
# For each build: 5 fresh-process rounds of run_cfg.py on core 3 under the lock, on the 7 twins
# and on the 14 shipped points, one close (month -1), base curve and one parallel shock
# (--shocks=-1,0 with the one-tenor shock file).
S=$(cd "$(dirname "$0")" && pwd)
OUT=$1; shift
I=/root/alm_build/m2/s0a/inputs
WT=/home/user/alm_build/m2-s0a
MX=/home/user/alm_build/m2-mxcy:/home/user/alm_build/m2-modelx:$WT
for spec in "$@"; do
  name=${spec%%:*}; rest=${spec#*:}; build=${rest%%:*}; pp=$MX
  case $rest in *:9599) pp=$WT ;; esac
  for book in twins_p60 shipped_p60; do
    echo "# config $name $book" >> $OUT
    PYTHONPATH=$pp /home/user/alm_build/quiet-run sh $S/time_runs.sh $OUT ${ROUNDS:-5} $build --input $I/$book --shocks=-1,0
  done
done
