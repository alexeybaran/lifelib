#!/bin/bash
# run the rerun.sh groups one by one, each under the machine-wide timing lock
cd "$(dirname "$0")"
for g in A B C D; do
  /home/user/alm_build/quiet-run ./rerun.sh $g 2>> results/quiet_load.log
  echo "group $g done $(date +%T)" >> results/quiet_load.log
done
