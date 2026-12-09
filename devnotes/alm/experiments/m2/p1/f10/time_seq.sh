#!/bin/sh
# F10: the 8-trial simple-policy solve with the F8 native build and the F10 build (inline memo
# read + per-leg cursor), 5 processes each, in turn.  Builds: /root/alm_build/m2/a3/native_f8
# (git archive of m2/native at the F6 commit, setup.py build_ext --inplace) and
# /root/alm_build/m2/a3/native (this tree's m2/native).
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
for i in 1 2 3 4 5; do
  ALM_NATIVE=/root/alm_build/m2/a3/native_f8 taskset -c 3 $PY seq10.py seq f8build > /dev/null || exit 1
  ALM_NATIVE=/root/alm_build/m2/a3/native taskset -c 3 $PY seq10.py seq f10build > /dev/null || exit 1
done
