#!/usr/bin/env bash
# Complete handover including the supplementary audits and measurements.
set -euo pipefail
cd "$(dirname "$0")"
log=$(mktemp)
bash replay.sh | tee "$log"
work=$(sed -n '1s/^Work and fresh evidence under //p' "$log")
test -s "$work/public/accepted.json"
source ../next/env.sh
export OPENBLAS_NUM_THREADS=1 PYTHONOPTIMIZE=0
python transfer/run.py >"$work/transfer.json"
python transfer/adapters.py >"$work/transfer-adapters.json"
python inventory.py "$work" >"$work/inventory.json"
python profile_edits.py "$work" >"$work/clean.jsonl"
python resident/queries.py "$work" >"$work/resident.jsonl"
python measurements.py "$work" | tee "$work/medians.txt"
python verify_archive.py
echo "Replay results in $work"
