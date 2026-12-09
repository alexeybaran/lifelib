#!/bin/sh
# W14 timings: R processes of one batch, pinned to core 3, under quiet-run (the lock and the load).
# usage: time_w14.sh WL N R TAG [batch options...]   env: MEM=default|trim (default trim), PIN (default 3)
# -> results/time_<WL>.jsonl (one line per process, tag TAG)
WL=$1; N=$2; R=$3; TAG=$4; shift 4
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PY:-/root/.venv-alm/bin/python}
PIN=${PIN:-3}
if [ "${MEM:-trim}" = trim ]; then export MALLOC_MMAP_THRESHOLD_=131072 W14_TRIM=1; fi
export OUT=${OUT:-$HERE/results/time_$WL.jsonl}
exec /home/user/alm_build/quiet-run sh -c '
  i=0; while [ $i -lt '"$R"' ]; do
    taskset -c '"$PIN"' '"$PY"' '"$HERE"'/batch_w14.py '"$WL $N"' --save --tag '"$TAG"' "$@" | tail -1
    i=$((i+1)); done' sh "$@"
