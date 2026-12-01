#!/bin/bash
# runbench.sh LABEL PY BUILD MODE INPUTS LEVEL REPEATS [extra run.py args]
# Runs lifelib-assets' run.py (copy under alm_build) pinned to core 0, REPEATS fresh processes;
# keeps run_summary.json + uptime + sha256 of outputs per run under results/runs/LABEL/rK.
set -u
LABEL=$1; PY=$2; BUILD=$3; MODE=$4; IN=$5; LEVEL=$6; REP=$7; shift 7
RES=/home/user/lifelib/devnotes/alm/experiments/x-upstream/results/runs/$LABEL
REPO=/home/user/alm_build/x-upstream/lifelib-assets
OUTB=/home/user/alm_build/x-upstream/out/$LABEL
mkdir -p $RES
for k in $(seq 1 $REP); do
  mkdir -p $RES/r$k; rm -rf $OUTB; uptime > $RES/r$k/uptime_before.txt
  BONDPORTFOLIO_BUILD=$BUILD taskset -c 0 $PY -B $REPO/bond_portfolio/run.py --inputs $IN --out $OUTB --mode $MODE --output-level $LEVEL "$@" > $RES/r$k/stdout.txt 2>&1
  echo "exit=$?" >> $RES/r$k/stdout.txt
  uptime > $RES/r$k/uptime_after.txt
  cp $OUTB/run_summary.json $RES/r$k/ 2>/dev/null
  (cd $OUTB 2>/dev/null && sha256sum *.csv > $RES/r$k/sha256.txt)
done
