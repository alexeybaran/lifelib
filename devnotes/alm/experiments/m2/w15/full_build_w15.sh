#!/bin/sh
# The DV01 proof of the W15 compiler changes (W7's full_build.sh with the W15 worktrees): S0a's
# full_clangO0 build (the full DV01 SEC model, shipped book, clang -O0) with the W15 compiler,
# then the full report against 1213.0078861005604 (S0a's report_check.py).
S=$(cd "$(dirname "$0")" && pwd)
S0A=$S/../s0a
WT=$(cd "$S/../../../../.." && pwd)
W=/root/alm_build/m2/w15
PY=/root/.venv-alm/bin/python
B=$W/full_w15
PYCFLAGS=$($PY -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))")
a=$(date +%s)
env PYTHONPATH=/home/user/alm_build/m2-w15-mxcy:/home/user/alm_build/m2-modelx:$WT \
  S0A_REALCC=clang CFLAGS="$PYCFLAGS -O0" $PY $S0A/build_cfg.py $B -- --log-level INFO > $W/full_w15_build.log 2>&1
echo "full_w15 exit $? $(( $(date +%s) - a )) s $(git -C /home/user/alm_build/m2-w15-mxcy log --oneline -1)" >> $W/full_w15_build.log
env PYTHONPATH=/home/user/alm_build/m2-modelx:$WT $PY $S0A/report_check.py $B --json $S/results/report_full_w15.json
