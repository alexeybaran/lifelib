#!/usr/bin/env bash
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd); B=~/alm_build/core1; PY=~/.venv-alm/bin/python; PYT=~/.venv-alm-ft/bin/python
O=$B/final; mkdir -p $O; cd "$HERE"
one() { grep '^{' ; }
uptime >> $O/uptime.txt
for r in 0 1; do for i in 1 2 3; do taskset -c 0 $PY bench/w1.py $B/w1exp core_model $r 2>/dev/null | one >> $O/w1_exp_$r.jsonl; done; done
for r in 0 1; do taskset -c 0 $PY bench/w1_live.py 120 $r 2>/dev/null | one >> $O/w1_live120_$r.jsonl; done
for d in dec1k dec10k; do for r in 0 1; do for i in 1 2 3; do taskset -c 0 $PY bench/decision.py run $B/$d $r 2>/dev/null | one >> $O/decision_${d}_$r.jsonl; done; done; done
for r in 0 1 2 3 4; do for i in 1 2 3; do taskset -c 0 $PY bench/cohorts.py run $B/cohorts $r 2>/dev/null | one >> $O/cohorts.jsonl; done; done
uptime >> $O/uptime.txt
echo part1-done
