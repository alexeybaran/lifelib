#!/bin/bash
# Project once, discount many: before (31a3466: every view projected and run through its
# waterfall) / after, alternating builds, fresh process per row, $ROUNDS rounds.
#   (a)  every loan fixed, CPR by age, fixed tranche coupons   (loans once, cash re-discounted)
#   (a') every loan fixed, CPR by age, the standard deal        (loans once, waterfalls per view)
#   (b)  the standard pool (30% floating), CPR by age           (fixed loans once)
#   (c)  the standard rate-dependent model                      (must be unchanged)
# One thread pinned (3.13); four threads unpinned (3.14t). -> results/once.jsonl
set -u
cd "$(dirname "$0")"
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
Q=${QUIET:-/home/user/alm_build/quiet-run}
[ -x "$Q" ] || Q=
BEFORE=${BEFORE:-$HOME/alm_build/abs2_31a3466}
OUT=${OUT:-results/once.jsonl}
ROUNDS=${ROUNDS:-3}
row() {  # build, case label, then the bench command
  local b=$1 c=$2; shift 2
  local dir=$HOME/alm_build/abs2; [ "$b" = before ] && dir=$BEFORE
  ABS2_BUILD=$dir $Q "$@" | python3 -c "import json,sys; r=json.load(sys.stdin); r['build']='$b'; r['case']='$c'; print(json.dumps(r))" >> $OUT
}
CASES=("a:cpr_age --fixed --fixed-tranches" "a2:cpr_age --fixed" "b:cpr_age" "c:fused")
for round in $(seq $ROUNDS); do
  for b in before after; do
    for cs in "${CASES[@]}"; do
      c=${cs%%:*}; a=${cs#*:}; v=${a%% *}; f=${a#$v}
      row $b $c taskset -c 0 $PY313 bench.py $v 10000 date --repeats 5 $f
      row $b $c taskset -c 0 $PY313 bench.py $v 10000 dates --repeats 2 $f
      row $b $c $PY314 bench.py $v 10000 date --threads 4 --repeats 5 $f
      row $b $c $PY314 bench.py $v 10000 dates --threads 4 --repeats 2 $f
    done
  done
done
python3 - "$OUT" <<'EOF'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1])]
best = {}
for r in rows:
    k = (r['case'], r['what'], r['threads'], r['build'])
    best[k] = min(best.get(k, 9e9), r['wall_min'])
for (c, w, t, _) in sorted({k[:3] + ('',) for k in best}):
    bb, aa = best.get((c, w, t, 'before')), best.get((c, w, t, 'after'))
    if bb and aa:
        print('%-3s %-5s threads %d  before %.3f  after %.3f  (%+.0f%%)' % (c, w, t, bb, aa, 100 * (aa / bb - 1)))
EOF
