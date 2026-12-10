#!/usr/bin/env bash
# A/B timing for the speed round: interleaved runs of two build folders (A = $1, B = $2), 1 worker, f64, the timing
# book (twins1050 for DV01), PILOT_REPS=1 per run, ROUNDS rounds; prints the best of each per model.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
A=$1; B=$2; MODELS="${3:-myga ulsg va dv01}"; ROUNDS=${ROUNDS:-5}; W=${W:-1}
O=$(mktemp -d)
for m in $MODELS; do
  b=timing; [ "${m#dv01}" != "$m" ] && b=twins1050
  ba=99; bb=99
  for r in $(seq $ROUNDS); do
    for x in A B; do
      dir=$A; [ $x = B ] && dir=$B
      t=$(PILOT_DATA="$HERE/build/$m/data" PILOT_REPS=1 "$dir/$m/f64/bin/pilot" loop-run $b $W "$O/$x" 2>/dev/null | python3 -c "import json,sys;print(json.loads(sys.stdin.read())['best_s'])")
      if [ $x = A ]; then ba=$(python3 -c "print(min($ba,$t))"); else bb=$(python3 -c "print(min($bb,$t))"); fi
    done
  done
  python3 -c "print('$m W=$W  A %.4f  B %.4f  B/A %.3f' % ($ba, $bb, $bb/$ba))"
done
rm -rf "$O"
