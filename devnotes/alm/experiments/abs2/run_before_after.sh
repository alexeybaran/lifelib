#!/bin/bash
# Before / after the kernel optimisation, alternating builds (fresh process per row, 3 rounds):
#   before = loanlib of an earlier commit built in $BEFORE (default ~/alm_build/abs2_before:
#            ead2bdf; model dirs symlinked to the current build)
#   after  = this loanlib in ~/alm_build/abs2
# One thread pinned (3.13); four threads unpinned (3.14t). -> $OUT (results/before_after.jsonl)
#   BEFORE=~/alm_build/abs2_aeed603 OUT=results/loan_rows_cost.jsonl ./run_before_after.sh
#   (the per-loan rows commit against aeed603: the default path must not slow down)
set -u
cd "$(dirname "$0")"
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
Q=${QUIET:-/home/user/alm_build/quiet-run}
[ -x "$Q" ] || Q=
BEFORE=${BEFORE:-$HOME/alm_build/abs2_before}
OUT=${OUT:-results/before_after.jsonl}
ROUNDS=${ROUNDS:-3}
row() {  # build label, then the bench command
  local b=$1; shift
  local dir=$HOME/alm_build/abs2; [ "$b" = before ] && dir=$BEFORE
  ABS2_BUILD=$dir $Q "$@" | python3 -c "import json,sys; r=json.load(sys.stdin); r['build']='$b'; print(json.dumps(r))" >> $OUT
}
for round in $(seq $ROUNDS); do
  for b in before after; do
    for v in fused tables; do
      row $b taskset -c 0 $PY313 bench.py $v 10000 path --repeats 5
      row $b taskset -c 0 $PY313 bench.py $v 10000 date --repeats 5
    done
    row $b taskset -c 0 $PY313 bench.py fused 10000 dates --repeats 2
    row $b $PY314 bench.py fused 10000 path --threads 4 --repeats 5
    row $b $PY314 bench.py fused 10000 date --threads 4 --repeats 5
    row $b $PY314 bench.py fused 10000 dates --threads 4 --repeats 2
  done
done
python3 - "$OUT" <<'EOF'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
best = {}
for r in rows:
    k = (r['variant'], r['what'], r['threads'], r['build'])
    best[k] = min(best.get(k, 9e9), r['wall_min'])
for (v, w, t, b) in sorted({k[:3] + ('',) for k in best}):
    bb, aa = best.get((v, w, t, 'before')), best.get((v, w, t, 'after'))
    if bb and aa:
        print('%-7s %-5s threads %d  before %.3f  after %.3f  (%+.0f%%)' % (v, w, t, bb, aa, 100 * (aa / bb - 1)))
EOF
