#!/usr/bin/env bash
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd); B=~/alm_build/core1; PY=~/.venv-alm/bin/python; PYT=~/.venv-alm-ft/bin/python
O=$B/final; mkdir -p $O; cd "$HERE"
one() { grep '^{' ; }
uptime >> $O/uptime.txt
# liability copy of the new compiled package with the 1,000-policy book
rm -rf $B/liab1000; mkdir -p $B/liab1000; cp -r $B/w1cmp/core_model_cy $B/w1cmp/core_model $B/w1cmp/*.csv $B/liab1000/
cp $B/liabbook/model_point_table_sec.csv $B/liab1000/
for r in 0 1; do for i in $(seq 7); do taskset -c 0 $PY bench/w1.py $B/w1cmp core_model_cy $r 2>/dev/null | one >> $O/w1_cmp_$r.jsonl; done; done
for r in 2 3; do for i in 1 2 3; do taskset -c 0 $PY bench/w1.py $B/w1cmp core_model_cy $r 2>/dev/null | one >> $O/w1_cmp_$r.jsonl; done; done
for ratio in 0 10; do for i in 1 2 3; do taskset -c 0 $PY bench/liab.py run $B/liab1000 core_model_cy $ratio 600 2>/dev/null | one >> $O/liab_$ratio.jsonl; done; done
for w in 1 2 4; do for i in 1 2 3; do ALMCORE_PATH=$B/pkg314t $PYT bench/parallel.py run $B/par core_model $w 4 2>/dev/null | one >> $O/parallel.jsonl; done; done
uptime >> $O/uptime.txt
echo part2-done
