#!/bin/bash
export HOME=/home/user/alm_build/rev6-scratch/bhome
export ALM_BUILD=/home/user/alm_build/rev6-scratch/bhome/alm_build/core1
export PYTHONDONTWRITEBYTECODE=1
cd /home/user/alm_build/rev6-scratch
/root/.venv-alm/bin/python before_cash.py /home/user/alm_build/rev6-scratch/before/devnotes/alm/core cash_before.json 0,2,3,4,9,12,13,14,15,20,22,24,27,28,29,31,32,35,38,39,41,43
