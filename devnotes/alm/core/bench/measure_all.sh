#!/usr/bin/env bash
# CORE-1 measurements of record (PLAN section 1 protocol: fresh process per repeat, taskset -c 0
# for single-thread timings, min and median of repeats, absolute times with sizes, peak RSS).
# Run on a quiet machine after the builds listed in rerun.sh.  Output: ~/alm_build/core1/final
set -uo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
B=~/alm_build/core1
PY=~/.venv-alm/bin/python
PYT=~/.venv-alm-ft/bin/python
O=$B/final
mkdir -p "$O"
cd "$HERE"
R=${REPEATS:-7}
uptime > "$O/uptime_start.txt"
one() { grep '^{' ; }
# W1 compiled: all / selective / mandate / merged
for r in 0 1; do for i in $(seq $R); do taskset -c 0 $PY bench/w1.py $B/w1cmp core_model_cy $r 2>/dev/null | one >> $O/w1_cmp_$r.jsonl; done; done
for r in 2 3; do for i in 1 2 3; do taskset -c 0 $PY bench/w1.py $B/w1cmp core_model_cy $r 2>/dev/null | one >> $O/w1_cmp_$r.jsonl; done; done
# W1 exported
for r in 0 1; do for i in 1 2 3; do taskset -c 0 $PY bench/w1.py $B/w1exp core_model $r 2>/dev/null | one >> $O/w1_exp_$r.jsonl; done; done
# W1 live, scaled to 120 months
for r in 0 1; do taskset -c 0 $PY bench/w1_live.py 120 $r 2>/dev/null | one >> $O/w1_live120_$r.jsonl; done
# liabilities: 1,000 policies, 50 annual closes, base + 5 key rates, compiled
for ratio in 0 10; do for i in 1 2 3; do taskset -c 0 $PY bench/liab.py run $B/liab1000 core_model_cy $ratio 600 2>/dev/null | one >> $O/liab_$ratio.jsonl; done; done
# one decision, 5,000 held: ~1,000 and ~10,000 candidates, rule and LP
for d in dec1k dec10k; do for r in 0 1; do for i in 1 2 3; do taskset -c 0 $PY bench/decision.py run $B/$d $r 2>/dev/null | one >> $O/decision_${d}_$r.jsonl; done; done; done
# many small cohorts: monthly decisions over 240 months, merging off / every decision / thresholds
for r in 0 1 2 3 4; do for i in 1 2 3; do taskset -c 0 $PY bench/cohorts.py run $B/cohorts $r 2>/dev/null | one >> $O/cohorts.jsonl; done; done
# scenarios in parallel: exported W1-size model, annuity liabilities, 4 G2++ paths, 3.14t
for w in 1 2 4; do for i in 1 2 3; do ALMCORE_PATH=$B/pkg314t $PYT bench/parallel.py run $B/par core_model $w 4 2>/dev/null | one >> $O/parallel.jsonl; done; done
# live == exported == compiled
$PY bench/parity.py check $B/parity > $O/parity.json 2>/dev/null
uptime > "$O/uptime_end.txt"
echo done
