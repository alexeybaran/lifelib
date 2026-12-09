#!/bin/sh
# The final W0 proof suite, logs to $OUT (default /root/alm_build/m2/w0/final).
# usage: final_all.sh A | B      (A: live and plain; B: exported, compiled -O0 and -O3, the thread
#                                  variants, the 1,000 sample, the guards; run A and B side by side)
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1
OUT=${OUT:-/root/alm_build/m2/w0/final}
mkdir -p "$OUT"
PY=/root/.venv-alm/bin/python
B0=/root/alm_build/m2/w0/b_O0; B3=/root/alm_build/m2/w0/b_O3
N0=/root/alm_build/m2/w0/native_O0; N3=/root/alm_build/m2/w0/native
if [ "$1" = A ]; then
  ALM_NATIVE=$N0 sh checks_all.sh live > "$OUT/live.log" 2>&1
  ALM_NATIVE=$N0 $PY check_w0.py simple live 1000 > "$OUT/s1000_live.log" 2>&1
  ALM_NATIVE=$N0 W0_BUILD=$B0 sh plain_all.sh tapes > "$OUT/plain.log" 2>&1
fi
if [ "$1" = B ]; then
  ALM_NATIVE=$N0 W0_BUILD=$B0 sh checks_all.sh nomx > "$OUT/nomx.log" 2>&1
  ALM_NATIVE=$N0 W0_BUILD=$B0 sh checks_all.sh cy > "$OUT/cy_O0.log" 2>&1
  ALM_NATIVE=$N3 W0_BUILD=$B3 W0_TAG=_O3 sh checks_all.sh cy > "$OUT/cy_O3.log" 2>&1
  : > "$OUT/extra.log"
  for k in 1 4; do
    for n in 100 5000; do
      ALM_NATIVE=$N3 W0_BUILD=$B3 W0_TAG=_O3 W0_THREADS=$k $PY check_w0.py simple cy $n 2>&1 | tail -1 >> "$OUT/extra.log"
    done
    ALM_NATIVE=$N3 W0_BUILD=$B3 W0_TAG=_O3 W0_THREADS=$k $PY check_w0.py link cy sec14 5000 2>&1 | tail -1 >> "$OUT/extra.log"
  done
  : > "$OUT/s1000.log"
  for k in nomx cy; do
    ALM_NATIVE=$N0 W0_BUILD=$B0 $PY check_w0.py simple $k 1000 2>&1 | tail -1 >> "$OUT/s1000.log"
  done
  ALM_NATIVE=$N3 W0_BUILD=$B3 W0_TAG=_O3 $PY check_w0.py simple cy 1000 2>&1 | tail -1 >> "$OUT/s1000.log"
  ALM_NATIVE=$N0 W0_BUILD=$B0 $PY -m pytest -q -p no:cacheprovider test_guards_w0.py > "$OUT/guards.log" 2>&1
fi
echo "final_all $1 done"
