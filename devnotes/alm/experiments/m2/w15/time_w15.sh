#!/bin/sh
# W15 timings: R processes of one batch, pinned to core 3, under quiet-run (the lock and the load).
# usage: time_w15.sh WL N R TAG [batch options...]
# env: WHICH=w15 (default: batch_w15.py, released items freed by their reference count, the mmap
#      threshold; no gc.collect or malloc_trim) | w14 (W14's batch_w14.py and builds as W14 timed
#      them: the mmap threshold, gc.collect and malloc_trim per release); PIN (default 3)
# -> results/time_<WHICH>_<WL>.jsonl (one line per process, tag TAG)
WL=$1; N=$2; R=$3; TAG=$4; shift 4
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PY:-/root/.venv-alm/bin/python}
PIN=${PIN:-3}
WHICH=${WHICH:-w15}
export MALLOC_MMAP_THRESHOLD_=131072
if [ "$WHICH" = w14 ]; then export W14_TRIM=1; SCRIPT=$HERE/../w14/batch_w14.py
else export W14_TRIM=0; SCRIPT=$HERE/batch_w15.py; fi
export OUT=${OUT:-$HERE/results/time_${WHICH}_$WL.jsonl}
exec /home/user/alm_build/quiet-run sh -c '
  i=0; while [ $i -lt '"$R"' ]; do
    taskset -c '"$PIN"' '"$PY"' '"$SCRIPT"' '"$WL $N"' --save --tag '"$TAG"' "$@" | tail -1
    i=$((i+1)); done' sh "$@"
