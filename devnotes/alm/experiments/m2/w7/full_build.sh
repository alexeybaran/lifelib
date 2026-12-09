#!/bin/sh
# The DV01 proof of the W7 compiler changes: S0a's full_clangO0 build (the full DV01 SEC model,
# shipped book, clang -O0) with the W7 compiler worktree, then the full report against
# 1213.0078861005604 (S0a's report_check.py).  Run under quiet-run.
S0A=/home/user/alm_build/m2-w7/devnotes/alm/experiments/m2/s0a
W=/root/alm_build/m2/w7
PY=/root/.venv-alm/bin/python
B=$W/full_w7
PYCFLAGS=$($PY -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))")
a=$(date +%s)
env PYTHONPATH=/home/user/alm_build/m2-w7-mxcy:/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-w7 \
  S0A_REALCC=clang CFLAGS="$PYCFLAGS -O0" $PY $S0A/build_cfg.py $B -- --log-level INFO > $W/full_w7_build.log 2>&1
echo "full_w7 exit $? $(( $(date +%s) - a )) s $(git -C /home/user/alm_build/m2-w7-mxcy log --oneline -1)" >> $W/full_w7_build.log
env PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-w7 $PY $S0A/report_check.py $B \
  --json /home/user/alm_build/m2-w7/devnotes/alm/experiments/m2/w7/results/report_full_w7.json
