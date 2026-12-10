#!/bin/sh
# the remaining experiment groups, in order (after the DV01 groups)
cd "$(dirname "$0")"
PY=/root/.venv-alm/bin/python
while pgrep -f "experiments.py dv01_25bp dv01" > /dev/null; do sleep 5; done
$PY experiments.py min myga_sites ulsg_sites > logs/exp_min_sites.log 2>&1
$PY experiments.py shock_sweep > logs/exp_shock.log 2>&1
$PY experiments.py dv01_sites_1bp dv01_sites > logs/exp_dv01_sites.log 2>&1
