#!/bin/bash
# ABS-2: tests and headline numbers from the built artifacts (~10 minutes; no build).
# Builds (outside the repository, ~/alm_build/abs2; ~25 minutes):
#   $PY313 build.py lib; $PY314 build.py lib; $PY313 build.py model; $PY314 build.py model
# Full matrices: run_parity.sh (~30 min), run_bench.sh (~1.5 h).
set -eu
cd "$(dirname "$0")"
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
# timed rows run under the machine-wide lock when it exists (the orchestrator's machine)
Q=${QUIET:-/home/user/alm_build/quiet-run}
[ -x "$Q" ] || Q=
OUT=results/rerun.jsonl
: > $OUT
echo "== $(uptime)"
echo "== tests (library + live model)"
$PY313 -m pytest -q tests 2>&1 | tail -1
echo "== parity with the oracle, compiled (static: 4 scenarios; revolving)"
for v in fused tables chunked cells user_age; do
  $PY313 parity.py $v compiled | python3 -c "import json,sys; r=json.load(sys.stdin); print('%-9s compiled 3.13  max rel err %.1e  pass %s' % (r['variant'], r['max'], r['pass']))"
done
$PY314 parity.py fused compiled 4 | python3 -c "import json,sys; r=json.load(sys.stdin); print('fused     compiled 3.14t 4 threads  max rel err %.1e  pass %s' % (r['max'], r['pass']))"
echo "== timings, 10,000 loans, 360 months, compiled, one thread (core 0), 3 repeats"
for v in fused tables chunked cells; do
  $Q taskset -c 0 $PY313 bench.py $v 10000 path --repeats 3 >> $OUT
  $Q taskset -c 0 $PY313 bench.py $v 10000 date --repeats 3 >> $OUT
done
$Q taskset -c 0 $PY313 bench.py fused 10000 dates --repeats 3 >> $OUT
$Q $PY314 bench.py fused 10000 date --threads 4 --repeats 3 >> $OUT
python3 summarize.py $OUT
echo "== $(uptime)"
