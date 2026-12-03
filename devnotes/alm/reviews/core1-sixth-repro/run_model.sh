#!/bin/bash
source /home/user/alm_build/rev6-scratch/env.sh
cd /home/user/alm_build/review-core1-adv/devnotes/alm/core
O=/home/user/alm_build/rev6-scratch
date
$PY -m pytest -q -p no:cacheprovider --durations=15 tests/test_model.py > $O/pytest_model.out 2>&1; tail -1 $O/pytest_model.out
date
