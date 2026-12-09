#!/bin/sh
# Candidate 5 timings: 5 rounds, fresh process each, core 3, each process gated by waitq.py.
# lite_{lock,nolock} on its own book (14 points) and on book1050; full_{lock,nolock} on book1050;
# full_zp on book1050 and zp_dv01.py (Valuation item creation) on full_lock and full_zp (candidate 2);
# then one proof run of each full build on its own book (DV01 against 1213.0078861005604).
# Run under quiet-run.  Output: results/lock_time.jsonl (proof runs: results/lock_proof.jsonl).
S=$(cd "$(dirname "$0")" && pwd)
L=/root/alm_build/m2/w7/lock
B1050=/root/alm_build/m2/native-analysis/book1050
PY=/root/.venv-alm/bin/python
export PYTHONPATH=/home/user/alm_build/m2-w7:/home/user/alm_build/m2-modelx
export PYTHONDONTWRITEBYTECODE=1
for i in $(seq 1 ${ROUNDS:-5}); do
  for v in lock nolock; do
    for book in own $B1050; do
      python3 $S/waitq.py; taskset -c 3 $PY $S/lock_run.py lite $L/lite_$v $book > /dev/null
    done
    python3 $S/waitq.py; taskset -c 3 $PY $S/lock_run.py full $L/full_$v $B1050 > /dev/null
  done
  python3 $S/waitq.py; taskset -c 3 $PY $S/lock_run.py full $L/full_zp $B1050 > /dev/null
  for v in lock zp; do
    python3 $S/waitq.py; taskset -c 3 $PY $S/zp_dv01.py $L/full_$v > /dev/null
  done
done
for v in lock nolock zp; do
  W7_TIMEFILE=lock_proof.jsonl taskset -c 3 $PY $S/lock_run.py full $L/full_$v own
done
