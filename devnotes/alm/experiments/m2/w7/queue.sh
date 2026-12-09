#!/bin/sh
# The W7 measurement queue: each step under its own quiet-run (other workers can take the lock
# between steps).  Logs in /root/alm_build/m2/w7/queue_*.log.
S=$(cd "$(dirname "$0")" && pwd)
W=/root/alm_build/m2/w7
Q=/home/user/alm_build/quiet-run
for step in ${@:-lockbuild kft full locktime nocc zp ft ftlite}; do
  echo "== $step start $(date -u +%FT%TZ)" >> $W/queue.log
  case $step in
    lockbuild) $Q sh $S/lock_build.sh ;;
    kft)       (cd $S && $Q taskset -c 0-2 $W/venv-ft-build/bin/python build_model.py K $W/models/K_ft) ;;
    full)      $Q sh $S/full_build.sh ;;
    locktime)  $Q sh $S/lock_time.sh ;;
    nocc)      $Q sh $S/campaign_nocc.sh ;;
    zp)        $Q sh $S/zp_time.sh ;;
    ft)        $Q sh $S/ft_all.sh ;;
    ftlite)    $Q sh $S/ft_lite.sh ;;
  esac > $W/queue_$step.log 2>&1
  echo "== $step exit $? $(date -u +%FT%TZ)" >> $W/queue.log
done
