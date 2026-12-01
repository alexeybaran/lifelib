#!/bin/bash
cd "$(dirname "$0")"
FT=/home/user/.venv-alm-ft/bin/python; BT=/home/user/alm_build/x-prem/b314t
O=results/diag_workers.jsonl; : > $O
for w in 1 4; do
  PYTHONPATH=. timeout 600 $FT bench.py compiled $BT calibc --n 60 --repeats 3 --workers $w >> $O 2>>results/rerun.err
  PYTHONPATH=. timeout 600 $FT bench.py compiled $BT lockstep --n 300 --repeats 3 --workers $w >> $O 2>>results/rerun.err
  PYTHONPATH=. timeout 600 $FT bench.py compiled $BT calib --variant 0 --n 1000 --repeats 5 --workers $w >> $O 2>>results/rerun.err
done
