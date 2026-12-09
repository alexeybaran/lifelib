#!/bin/sh
# F2 timings: 3 rounds, interleaved hosts, one process each under the lock.
export PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:/root/alm_build/m2/a3/native:/root/alm_build/core1/pkg
Q=/home/user/alm_build/quiet-run
PY=/root/.venv-alm/bin/python
M="--model /root/alm_build/m2/a3/nhost"
for i in 1 2 3; do
  for r in 0 2; do
    for h in m1 py py-all cy cy-all; do
      $Q taskset -c 3 $PY native_run.py time $r $h $M --tag f2 > /dev/null
    done
    for h in m1 py cy; do
      $Q taskset -c 3 $PY native_run.py time $r $h $M --notime --tag f2 > /dev/null
    done
  done
done
