#!/bin/bash
# Parity with the oracle: every variant in live, export, compiled (3.13) and compiled on 3.14t
# with 1 and 4 workers / threads. Three processes at a time. -> results/parity.jsonl
set -u
cd "$(dirname "$0")"
PY313=${PY313:-$HOME/alm_build/venv313/bin/python}
PY314=${PY314:-$HOME/alm_build/venv314t/bin/python}
OUT=${OUT:-results/parity.jsonl}
VARS=${VARS:-"fused tables chunked grouped cells reference user_age"}
TMP=$(mktemp -d)
jobs_=()
for v in $VARS; do
  jobs_+=("$PY313 parity.py $v live" "$PY313 parity.py $v export" "$PY313 parity.py $v compiled"
          "$PY314 parity.py $v compiled 1" "$PY314 parity.py $v compiled 4")
done
i=0
for j in "${jobs_[@]}"; do
  i=$((i + 1))
  ( $j > $TMP/$i.json 2> $TMP/$i.err || echo "{\"failed\": \"$j\"}" > $TMP/$i.json ) &
  while [ "$(jobs -rp | wc -l)" -ge 3 ]; do sleep 1; done
done
wait
cat $TMP/*.json >> $OUT
python3 - "$OUT" <<'EOF'
import json, sys
for line in open(sys.argv[1]):
    r = json.loads(line)
    if 'failed' in r:
        print('FAILED', r['failed']); continue
    print('%-10s %-9s %-5s w%d  max %.1e  pass %s' % (r['variant'], r['runtime'], r['tag'], r['workers'], r['max'], r['pass']))
EOF
