#!/bin/bash
# X-UNIT headline numbers from the already-built artifacts in /home/user/alm_build/x-unit
# (kern313, kern314t, a313, b313, b314t, c313). Target: < 10 minutes on a quiet machine.
# Single-thread runs pinned with taskset -c 0; multi-worker runs (3.14t) unpinned.
# Prints a compact table; raw JSON lines go to results/rerun.jsonl.
set -u
cd "$(dirname "$0")"
OUT=results/rerun.jsonl
: > "$OUT"
PY=/home/user/.venv-alm/bin/python
FT=/home/user/.venv-alm-ft/bin/python
Q=/home/user/alm_build/quiet-run
[ -x "$Q" ] || Q=""
run() { $Q "$@" 2>/dev/null | grep '^{' | tail -1 >> "$OUT"; }

# H1/H2: pass 1 at W1 size (10,000 instruments, 5,000 active, 600 months, 50 dates, 14 shocks)
for rep in a b brows c; do run taskset -c 0 $PY bench.py $rep compiled 10000 total; done
for rep in b brows; do run taskset -c 0 $PY bench.py $rep compiled 10000 collect; done
# workers on free-threaded 3.14t (collect only, and with assembly)
for rep in b brows; do
  run taskset -c 0 $FT bench.py $rep compiled 10000 collect --workers 1
  run $FT bench.py $rep compiled 10000 collect --workers 4
done
run $FT bench.py brows compiled 10000 total --workers 4
# memory (one fresh process each)
for rep in a brows c; do run taskset -c 0 $PY bench.py $rep compiled 10000 total --mem; done
# evolving universe: dead rows (D/L = 0 and 9) and 26 cohort blocks vs one table, at date 25
run taskset -c 0 $PY bench_cohort.py a --part dead --ratios 0,9
run taskset -c 0 $PY bench_cohort.py a --part cohorts
run taskset -c 0 $PY bench_cohort.py b --part dead --ratios 0,9
run taskset -c 0 $PY bench_cohort.py b --part cohorts
run taskset -c 0 $PY bench_cohort.py c --part cohorts
$PY rerun_table.py "$OUT"
