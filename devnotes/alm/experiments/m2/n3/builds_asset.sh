#!/bin/sh
# Asset package builds under the timing lock, each against an unchanged liability build:
#   KL_O3, KL_O3_edit           against liab_O3        (optimised: Python's CFLAGS, gcc -O3)
#   KL_clangO0, KL_clangO0_edit against liab_clangO0   (prototyping: clang -O0)
# -> /root/alm_build/m2/n3/a/NAME/build.json; one JSON line each in results/builds_asset.jsonl
S=$(cd "$(dirname "$0")" && pwd)
A=/root/alm_build/m2/n3/a
B=/root/alm_build/m2/n3/b
PY=/root/.venv-alm/bin/python
for cfg in "KL_O3 liab_O3 O3" "KL_O3_edit liab_O3 O3 --edit" "KL_clangO0 liab_clangO0 clangO0" "KL_clangO0_edit liab_clangO0 clangO0 --edit"; do
  set -- $cfg
  N3_LIAB=$B/$2 /home/user/alm_build/quiet-run $PY $S/build_asset.py $A/$1 --cc $3 $4 | tail -1 >> $S/results/builds_asset.jsonl
done
