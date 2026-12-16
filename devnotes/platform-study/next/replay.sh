#!/usr/bin/env bash
set -euo pipefail
export PYTHONOPTIMIZE=0
cd "$(dirname "$0")"
mode=${1:-core}
if [[ $mode == audit ]]; then
  python report.py all | diff -u TABLES.md -
  python -c 'from checks import archive; archive()'
  exit
fi
[[ $mode == core || $mode == all ]]
work=$(mktemp -d ../replay-XXXXXXXX)
echo "New work directory $(realpath "$work")"
cp *.py *.sh manifest.json ledger.json "$work"
cd "$work"
mkdir receipts
mkdir -p ../verified/build
bash controls.sh >receipts/status
for c in base fee withdrawal lag2; do python regression.py "$c" >"receipts/$c.json"; done
if python checks.py >receipts/before.log 2>&1; then exit 1; fi
grep -q '100.08' receipts/before.log
python settlement.py >receipts/after.log
if [[ $mode == all ]]; then
  source env.sh
  mkdir -p "$HOME"
  for x in py cpp rs cs jl mojo codon; do python screen.py "$x" >"receipts/$x.jsonl"; done
  for x in roslyn julia; do
    bash native.sh "$x" >"receipts/$x.log"
    if bash native.sh "$x" helper >"receipts/$x-helper.log" 2>&1; then exit 1; fi
    grep -Ei 'unsupported (fee_helper|FeeHelper)' "receipts/$x-helper.log"
  done
fi
for rate in 0.01 0.02; do python spike.py "$rate" >"receipts/spike$rate.json"; done
bash cases.sh fee withdrawal guard three credit override base lag1 lag2 double restore >receipts/checked-status
for c in upstream credit two; do python extrapolate.py "$c" >"receipts/extra-$c.json"; done
python sessions.py >receipts/sessions.json
python flags.py >receipts/flags.log
python faults.py >receipts/faults.log
if [[ $mode == all ]]; then python report.py all; else python report.py; fi | tee TABLES.md
