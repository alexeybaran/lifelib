#!/bin/bash
# X-ABS headline numbers from the built artifacts (~3 minutes). Builds (outside the repo, in
# $HOME/alm_build/x-abs; ~10 minutes, can run in parallel):
#   $PY313 build_kernel.py ~/alm_build/x-abs/kern313; $PY314 build_kernel.py ~/alm_build/x-abs/kern314t
#   $PY313 compile_model.py a; $PY313 compile_model.py b; $PY313 compile_model.py c; $PY314 compile_model.py a
# Full matrix: run_bench.sh (reps b, c; ~1.5 h) and run_bench_a.sh (rep a on the final builds).
set -eu
cd "$(dirname "$0")"
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
OUT=results/rerun.jsonl
: > $OUT
echo "== uptime: $(uptime)"
echo "== parity with the oracle (compiled; static 3 scenarios + revolving)"
for rep in a b c; do $PY313 parity.py $rep compiled | python3 -c "import json,sys; r=json.load(sys.stdin); print(r['rep'], r['runtime'], 'max rel err', '%.1e' % r['max'], 'pass', r['pass'])"; done
$PY314 parity.py a compiled 4 | python3 -c "import json,sys; r=json.load(sys.stdin); print(r['rep'], r['runtime'], r['tag'], 'workers 4 max rel err', '%.1e' % r['max'], 'pass', r['pass'])"
echo "== timings (10,000 loans, 360 months)"
for rep in a b c; do taskset -c 0 $PY313 bench.py $rep compiled 10000 act --repeats 3 >> $OUT; done
for rep in a b c; do taskset -c 0 $PY313 bench.py $rep compiled 10000 w6 --date 0 --repeats 3 >> $OUT; done
for rep in a c; do taskset -c 0 $PY313 bench.py $rep compiled 10000 w6 --date 0 --nested 1 --repeats 3 >> $OUT; done
$PY314 bench.py a compiled 10000 w6 --date 0 --workers 4 --nested 1 --repeats 3 >> $OUT
$PY314 kbench.py $HOME/alm_build/x-abs/kern314t 10000 0 --repeats 3 > results/rerun_kbench.jsonl
taskset -c 0 $PY313 bench.py c compiled 10000 dates --nested 1 --repeats 1 >> $OUT
$PY314 bench.py a compiled 10000 dates --workers 4 --nested 1 --repeats 1 >> $OUT
python3 summarize.py $OUT
python3 -c "
import json
r = json.loads(open('results/rerun_kbench.jsonl').read())
print('kernel alone, 6 views at v=%d on 3.14t: per view %.3f s, nested %.3f s, nested on %d threads %.3f s' % (r['v'], r['views_min'], r['multi_min'], r['threads'], r['multiT_min']))"
echo "== uptime: $(uptime)"
